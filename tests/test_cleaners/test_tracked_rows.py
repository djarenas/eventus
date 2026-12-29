"""TrackedRows: the rows being cleaned, and what happens to each one."""
from __future__ import annotations

import dataclasses

import pandas as pd
import pytest

from eventus.cleaners.tracked_rows import TrackedRows
from eventus.reports import (
    ChangeStep,
    DropColumnsStep,
    MergeStep,
    RejectionStep
)

LOG_COLUMNS = ["original_row", "step", "action", "reason", "merged_into"]


@pytest.fixture
def rows(good_stays, stay_semantics):
    return TrackedRows(good_stays, stay_semantics)


@pytest.fixture
def merged():
    """Row 1 goes into row 0, and row 4 into row 3."""
    return pd.DataFrame(
        {"merged_into": [0, 3], "reason": ["same_day", "overlapping"]},
        index=[1, 4],
    )


def _mark(rows, *which) -> pd.Series:
    """True for these original rows."""
    return pd.Series(rows.data.index.isin(which), index=rows.data.index)


def _lines(rows) -> list[tuple]:
    """The log as plain tuples, with None where there is no merged_into."""
    log = rows.log.astype(object)
    log = log.where(log.notna(), None)
    return list(log.itertuples(index=False, name=None))


def _state(rows) -> tuple:
    return rows.data.copy(), len(rows.steps), rows.log.copy()


def _is_unchanged(rows, state) -> None:
    data, n_steps, log = state
    pd.testing.assert_frame_equal(rows.data, data)
    assert len(rows.steps) == n_steps
    pd.testing.assert_frame_equal(rows.log, log)


# ── At the start ──────────────────────────────────────────────────────────


def test_nothing_has_happened_yet(rows, good_stays):
    pd.testing.assert_frame_equal(rows.data, good_stays)
    assert rows.steps == []
    assert rows.log.empty
    assert list(rows.log.columns) == LOG_COLUMNS


def test_original_row_is_the_position_not_the_label(
    good_stays, stay_semantics
):
    good_stays.index = [7, 7, 7, 7, 7]
    rows = TrackedRows(good_stays, stay_semantics)
    assert rows.data.index.tolist() == [0, 1, 2, 3, 4]


def test_the_original_is_never_changed(good_stays, stay_semantics):
    before = good_stays.copy(deep=True)
    rows = TrackedRows(good_stays, stay_semantics)
    rows.data["dx"] = "changed"
    rows.reject("a_step", {"a_reason": _mark(rows, 0)})
    pd.testing.assert_frame_equal(good_stays, before)


# ── Rejecting ─────────────────────────────────────────────────────────────


def test_reject(rows):
    rows.reject(
        "outside_date_limits",
        {"before_date_floor": _mark(rows, 2)},
        {"date_floor": "2022-02-15"},
    )
    assert rows.data.index.tolist() == [0, 1, 3, 4]
    assert rows.steps == [
        RejectionStep(
            name="outside_date_limits",
            n_rows_in=5,
            n_rows_out=4,
            n_entities_in=3,
            n_entities_out=2,
            reasons={"before_date_floor": 1},
            settings={"date_floor": "2022-02-15"},
        )
    ]
    assert _lines(rows) == [
        (2, "outside_date_limits", "rejected", "before_date_floor", None)
    ]


def test_a_row_is_logged_once_for_each_reason(rows):
    rows.reject(
        "missing_dates",
        {
            "null_start_date": _mark(rows, 1, 4),
            "null_end_date": _mark(rows, 0, 4),
        },
    )
    assert rows.data.index.tolist() == [2, 3]
    assert rows.steps[0].n_rows_affected == 3
    assert rows.steps[0].reasons == {"null_start_date": 2, "null_end_date": 2}
    # in row order
    assert _lines(rows) == [
        (0, "missing_dates", "rejected", "null_end_date", None),
        (1, "missing_dates", "rejected", "null_start_date", None),
        (4, "missing_dates", "rejected", "null_start_date", None),
        (4, "missing_dates", "rejected", "null_end_date", None),
    ]


def test_a_step_that_finds_nothing_is_still_a_step(rows, good_stays):
    rows.reject("duplicates", {"duplicate_row": _mark(rows)})
    pd.testing.assert_frame_equal(rows.data, good_stays)
    assert rows.steps[0].name == "duplicates"
    assert rows.steps[0].reasons == {}
    assert rows.log.empty


def test_rows_with_no_entity_id_are_not_an_entity(good_stays, stay_semantics):
    good_stays["person_id"] = [1, 1, None, 3, 3]
    rows = TrackedRows(good_stays, stay_semantics)
    rows.reject("missing_entity_ids", {"null_entity_id": _mark(rows, 2)})
    assert rows.steps[0].n_entities_in == 2
    assert rows.steps[0].n_entities_lost == 0


# ── Changing ──────────────────────────────────────────────────────────────


def test_change(rows):
    new_data = rows.data.assign(dx=["I21", "I50", "changed", "E11", "E10"])
    rows.change(
        "causality",
        {"end_before_start_swapped": _mark(rows, 2)},
        new_data,
        {"causality_errors": "swap"},
    )
    assert rows.data["dx"].tolist() == ["I21", "I50", "changed", "E11", "E10"]
    assert rows.steps == [
        ChangeStep(
            name="causality",
            n_rows_in=5,
            n_rows_out=5,
            n_entities_in=3,
            n_entities_out=3,
            n_rows_changed=1,
            reasons={"end_before_start_swapped": 1},
            settings={"causality_errors": "swap"},
        )
    ]
    assert _lines(rows) == [
        (2, "causality", "changed", "end_before_start_swapped", None)
    ]


# ── Merging ───────────────────────────────────────────────────────────────


def test_merge(rows, merged):
    rows.merge(
        "close_in_time",
        rows.data.loc[[0, 2, 3]],
        merged,
        {"meaningful_gap_days": 1},
    )
    assert rows.data.index.tolist() == [0, 2, 3]
    assert rows.steps == [
        MergeStep(
            name="close_in_time",
            n_rows_in=5,
            n_rows_out=3,
            n_entities_in=3,
            n_entities_out=3,
            reasons={"same_day": 1, "overlapping": 1},
            reasons_by_column={
                "hospital_id": {
                    "A": {"same_day": 1}, "B": {"overlapping": 1}
                },
                "unit": {"icu": {"same_day": 1, "overlapping": 1}},
            },
            settings={"meaningful_gap_days": 1},
        )
    ]
    assert _lines(rows) == [
        (1, "close_in_time", "merged", "same_day", 0),
        (4, "close_in_time", "merged", "overlapping", 3),
    ]


def test_the_merged_rows_can_be_in_any_order(rows, merged):
    rows.merge("close_in_time", rows.data.loc[[3, 0, 2]], merged.loc[[4, 1]])
    assert rows.data.index.tolist() == [3, 0, 2]
    assert rows.log["original_row"].tolist() == [1, 4]
    assert rows.log["merged_into"].tolist() == [0, 3]


def test_merge_that_finds_nothing(rows, merged):
    rows.merge("close_in_time", rows.data, merged.head(0))
    assert rows.steps[0].reasons == {}
    assert rows.steps[0].reasons_by_column == {}
    assert rows.log.empty


def test_merge_without_defining_columns(good_stays, stay_semantics):
    semantics = dataclasses.replace(stay_semantics, also_defined_by=None)
    rows = TrackedRows(good_stays, semantics)
    rows.merge(
        "close_in_time",
        rows.data.drop(index=1),
        pd.DataFrame({"merged_into": [0], "reason": ["same_day"]}, index=[1]),
    )
    assert rows.steps[0].reasons_by_column == {}


# ── Dropping columns ──────────────────────────────────────────────────────


def test_drop_columns(rows):
    rows.data["insurer"] = "a"
    # a name can be a number in pandas
    rows.data[2022] = "b"
    before = rows.data.copy()
    rows.drop_columns(
        "columns_not_in_semantics", ["insurer", 2022], {"a_rule": True}
    )
    pd.testing.assert_frame_equal(
        rows.data, before.drop(columns=["insurer", 2022])
    )
    assert rows.steps == [
        DropColumnsStep(
            name="columns_not_in_semantics",
            n_rows_in=5,
            n_rows_out=5,
            n_entities_in=3,
            n_entities_out=3,
            columns_dropped=["insurer", "2022"],
            settings={"a_rule": True},
        )
    ]
    # the log is about rows
    assert rows.log.empty
    assert list(rows.log.columns) == LOG_COLUMNS


def test_drop_no_columns(rows, good_stays):
    rows.drop_columns("columns_not_in_semantics", [])
    pd.testing.assert_frame_equal(rows.data, good_stays)
    assert rows.steps[0].columns_dropped == []


# ── Several steps ─────────────────────────────────────────────────────────


def test_rows_keep_their_original_number_through_every_step(rows):
    rows.reject("first", {"a": _mark(rows, 0)})
    rows.change("second", {"b": _mark(rows, 2)}, rows.data.copy())
    rows.reject("third", {"c": _mark(rows, 1)})
    rows.merge(
        "fourth",
        rows.data.drop(index=4),
        pd.DataFrame({"merged_into": [3], "reason": ["d"]}, index=[4]),
    )
    assert rows.data.index.tolist() == [2, 3]
    assert _lines(rows) == [
        (0, "first", "rejected", "a", None),
        (2, "second", "changed", "b", None),
        (1, "third", "rejected", "c", None),
        (4, "fourth", "merged", "d", 3),
    ]
    assert [(s.n_rows_in, s.n_rows_out) for s in rows.steps] == [
        (5, 4), (4, 4), (4, 3), (3, 2)
    ]


def test_every_original_row_is_accounted_for(rows, merged):
    rows.merge("close_in_time", rows.data.loc[[0, 2, 3]], merged)
    rows.reject("later", {"a": _mark(rows, 2)})
    gone = rows.log.loc[rows.log["action"] != "changed", "original_row"]
    assert sorted([*rows.data.index, *gone]) == [0, 1, 2, 3, 4]


def test_no_rows_at_all(good_stays, stay_semantics, merged):
    rows = TrackedRows(good_stays.head(0), stay_semantics)
    rows.reject("first", {"a": _mark(rows)})
    rows.change("second", {"b": _mark(rows)}, rows.data)
    rows.merge("third", rows.data, merged.head(0))
    assert [s.n_rows_in for s in rows.steps] == [0, 0, 0]
    assert rows.log.empty
    assert list(rows.log.columns) == LOG_COLUMNS


def test_types_of_the_log(rows, merged):
    rows.reject("nothing", {"a": _mark(rows)})
    rows.merge("close_in_time", rows.data.loc[[0, 2, 3]], merged)
    rows.reject("later", {"a": _mark(rows, 2)})
    # whole numbers, not 0.0 and 3.0, although some are missing
    assert rows.log["original_row"].dtype == "int64"
    assert rows.log["merged_into"].dtype == "Int64"
    assert rows.log["merged_into"].isna().tolist() == [False, False, True]
    # and its own lines are numbered 0, 1, 2
    assert rows.log.index.tolist() == [0, 1, 2]


# ── Mistakes ──────────────────────────────────────────────────────────────


def test_reasons_must_be_about_the_rows_left(rows):
    old = _mark(rows, 1)
    rows.reject("first", {"a": _mark(rows, 0)})
    state = _state(rows)
    with pytest.raises(ValueError, match="the reason 'b' must have the same"):
        rows.reject("second", {"b": old})
    _is_unchanged(rows, state)


def test_new_data_must_have_the_same_rows(rows):
    state = _state(rows)
    with pytest.raises(ValueError, match="new_data must have the same rows"):
        rows.change("a_step", {"a": _mark(rows, 2)}, rows.data.head(4))
    _is_unchanged(rows, state)


@pytest.mark.parametrize(
    "left",
    [
        pytest.param([0, 2], id="row 3 vanished"),
        pytest.param([0, 2, 3, 4], id="row 4 is merged but still there"),
        pytest.param([0, 2, 2, 3], id="row 2 is there twice"),
    ],
)
def test_merging_accounts_for_every_row(rows, merged, left):
    state = _state(rows)
    with pytest.raises(ValueError, match="and only once"):
        rows.merge("close_in_time", rows.data.loc[left], merged)
    _is_unchanged(rows, state)


def test_rows_are_merged_into_rows_that_are_left(rows, merged):
    merged["merged_into"] = [4, 3]
    state = _state(rows)
    with pytest.raises(ValueError, match="'merged_into' must be the index"):
        rows.merge("close_in_time", rows.data.loc[[0, 2, 3]], merged)
    _is_unchanged(rows, state)


def test_nothing_changes_if_the_step_is_not_valid(rows):
    state = _state(rows)
    # merging must not lose an entity, and person 2 has only row 2
    with pytest.raises(ValueError, match="n_entities_out"):
        rows.merge(
            "close_in_time",
            rows.data.drop(index=2),
            pd.DataFrame({"merged_into": [1], "reason": ["a"]}, index=[2]),
        )
    _is_unchanged(rows, state)


# ── Printing ──────────────────────────────────────────────────────────────


def test_repr(rows, merged):
    rows.merge("close_in_time", rows.data.loc[[0, 2, 3]], merged)
    assert repr(rows) == (
        "TrackedRows(\n"
        "  rows left : 3\n"
        "  steps     : 1\n"
        "  log lines : 2\n"
        ")"
    )
