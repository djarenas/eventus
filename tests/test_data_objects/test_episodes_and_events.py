"""
What Episodes and Events check for themselves: their own columns, their
dates, blanks, and that no episode starts after it ends.

Each test breaks one cell of the good data, or one column.
"""
from __future__ import annotations

import dataclasses

import pandas as pd
import pytest

from eventus import Episodes, Events

each_child = pytest.mark.parametrize("child", ["Episodes", "Events"])

each_date_column = pytest.mark.parametrize(
    "child, column",
    [
        ("Episodes", "admit_date"),
        ("Episodes", "discharge_date"),
        ("Events", "visit_date"),
    ],
)

# Where the shared checks of the dates are
START = {
    "Episodes": "[Episodes] Error: [Intervals] Error: ",
    "Events": "[Events] Error: ",
}


def _with(data, column, value, row=1):
    """The data with one cell changed, whatever its type."""
    data[column] = data[column].astype(object)
    data.loc[row, column] = value
    return data


# ── Good data ─────────────────────────────────────────────────────────────


def test_dates_of_episodes(good_stays, stay_semantics):
    stays = Episodes(good_stays, stay_semantics).data
    assert list(stays["admit_date"].astype(str)) == [
        "2022-01-01", "2022-03-01", "2022-05-01"
    ]
    assert list(stays["discharge_date"].astype(str)) == [
        "2022-01-05", "2022-03-09", "2022-05-02"
    ]
    assert stays["admit_date"].dtype == "datetime64[s]"
    assert stays["discharge_date"].dtype == "datetime64[s]"


def test_dates_of_events(good_visits, visit_semantics):
    visits = Events(good_visits, visit_semantics).data
    assert list(visits["visit_date"].astype(str)) == [
        "2022-01-01", "2022-03-01", "2022-05-01"
    ]
    assert visits["visit_date"].dtype == "datetime64[s]"


@pytest.mark.parametrize(
    "child, words",
    [
        ("Episodes", ["Episodes(", "3", "2", "'admit_date'"]),
        ("Events", ["Events(", "'visit'", "3", "2", "'visit_date'"]),
    ],
)
def test_printing(good, child, words):
    cls, data, semantics = good[child]
    printed = repr(cls(data, semantics))
    for word in [*words, "'patient_id'"]:
        assert word in printed


# ── The right semantics and columns ───────────────────────────────────────


def test_episodes_need_episode_semantics(good_stays, visit_semantics):
    good_stays["visit_date"] = good_stays["admit_date"]
    with pytest.raises(TypeError) as error:
        Episodes(good_stays, visit_semantics)
    assert str(error.value) == (
        "[Episodes] Error: [Intervals] Error: semantics must be of type "
        "EpisodeSemantics, got EventSemantics"
    )


def test_events_need_event_semantics(good_visits, stay_semantics):
    with pytest.raises(TypeError) as error:
        Events(good_visits, stay_semantics)
    assert str(error.value) == (
        "[Events] Error: semantics must be of type EventSemantics, "
        "got EpisodeSemantics"
    )


@pytest.mark.parametrize(
    "child, column",
    [
        ("Episodes", "admit_date"),
        ("Episodes", "discharge_date"),
        ("Episodes", "stay_id"),
        ("Episodes", "stay_type"),
        ("Events", "visit_date"),
        ("Events", "visit_id"),
    ],
)
def test_a_column_is_missing(good, child, column):
    cls, data, semantics = good[child]
    with pytest.raises(ValueError) as error:
        cls(data.drop(columns=column), semantics)
    # the ID and type columns are checked by the child itself
    shared = column in ("admit_date", "discharge_date")
    start  = START[child] if shared else f"[{child}] Error: "
    assert str(error.value).startswith(
        f"{start}missing required columns: ['{column}']"
    )


@pytest.mark.parametrize(
    "child, not_named",
    [
        ("Episodes", {"episode_id_col": None, "episode_type_col": None}),
        ("Events", {"event_id_col": None}),
    ],
)
def test_id_and_type_columns_are_optional(good, child, not_named):
    cls, data, semantics = good[child]
    data = data.drop(
        columns=["stay_id", "stay_type", "visit_id"], errors="ignore"
    )
    assert len(cls(data, dataclasses.replace(semantics, **not_named))) == 3


# ── Dates ─────────────────────────────────────────────────────────────────


@each_date_column
@pytest.mark.parametrize(
    "bad", ["01/02/2022", "2022-02-30", "soon", "20220301"]
)
def test_one_date_in_the_wrong_format(good, child, column, bad):
    cls, data, semantics = good[child]
    with pytest.raises(ValueError) as error:
        cls(_with(data, column, bad), semantics)
    assert str(error.value) == (
        f"{START[child]}'{column}' has 1 date(s) not written like "
        f"'2022-01-31', e.g. '{bad}'. "
        f"Use {child}Cleaner to handle these first."
    )


@each_date_column
def test_one_date_is_a_number(good, child, column):
    cls, data, semantics = good[child]
    with pytest.raises(TypeError) as error:
        cls(_with(data, column, 20220301), semantics)
    assert str(error.value).startswith(
        f"{START[child]}'{column}' must have dates, got int 20220301"
    )


@each_date_column
def test_one_date_has_a_time_zone(good, child, column):
    cls, data, semantics = good[child]
    with pytest.raises(ValueError) as error:
        cls(_with(data, column, "2022-03-01T10:00:00-05:00"), semantics)
    message = str(error.value)
    assert message.startswith(f"{START[child]}'{column}' has dates with a")
    assert "time zone" in message


@pytest.mark.parametrize(
    "child, column, finer, day",
    [
        ("Episodes", "admit_date", "2022-03-01 10:45", "2022-03-01"),
        ("Episodes", "discharge_date", "2022-03-09 23:59", "2022-03-09"),
        ("Events", "visit_date", "2022-03-01 10:45", "2022-03-01"),
    ],
)
def test_times_are_rounded_down_with_a_warning(
    good, child, column, finer, day
):
    cls, data, semantics = good[child]
    who     = "Intervals" if child == "Episodes" else child
    message = rf"\[{who}\] Warning: '{column}' has 1 date\(s\) finer"
    with pytest.warns(UserWarning, match=message) as caught:
        records = cls(_with(data, column, finer), semantics)
    assert records.data.loc[1, column] == pd.Timestamp(day)
    # the warning points at the user's line, not at eventus
    assert caught[0].filename == __file__


@each_date_column
@pytest.mark.filterwarnings("ignore:.*not used yet")
def test_times_are_kept_when_the_resolution_asks_for_them(
    good, child, column
):
    cls, data, semantics = good[child]
    to_the_minute = dataclasses.replace(semantics, time_resolution="minute")
    for name in data.columns.intersection(
        ["admit_date", "discharge_date", "visit_date"]
    ):
        data[name] = data[name] + " 10:45"
    records = cls(data, to_the_minute)
    kept = records.data[column].astype(str)
    assert all(text.endswith(" 10:45:00") for text in kept)


# ── Blanks ────────────────────────────────────────────────────────────────


@each_date_column
@pytest.mark.parametrize("blank", [None, "", "  ", float("nan"), pd.NaT])
def test_one_date_is_blank(good, child, column, blank):
    cls, data, semantics = good[child]
    with pytest.raises(ValueError) as error:
        cls(_with(data, column, blank), semantics)
    assert str(error.value) == (
        f"{START[child]}'{column}' contains 1 null value(s). "
        f"Example entity IDs: [1]. "
        f"Use {child}Cleaner to handle these first."
    )


@each_child
def test_one_entity_id_is_blank(good, child):
    cls, data, semantics = good[child]
    with pytest.raises(ValueError) as error:
        cls(_with(data, "patient_id", None), semantics)
    assert str(error.value) == (
        f"{START[child]}'patient_id' contains 1 null value(s). "
        f"Use {child}Cleaner to handle these first."
    )


# ── Causality ─────────────────────────────────────────────────────────────


def test_one_episode_starts_after_it_ends(good_stays, stay_semantics):
    # the stay ended on 2022-03-09
    bad = _with(good_stays, "admit_date", "2022-03-10")
    with pytest.raises(ValueError) as error:
        Episodes(bad, stay_semantics)
    message = str(error.value)
    assert message.startswith(
        "[Episodes] Error: [Intervals] Error: 1 row(s) violate causality"
    )
    assert "2022-03-10" in message and "2022-03-09" in message
    assert message.endswith("Use EpisodesCleaner to handle these first.")


# ── Allowed: these are for the cleaner to decide ──────────────────────────


def test_an_episode_can_start_and_end_on_the_same_day(
    good_stays, stay_semantics
):
    same_day = _with(good_stays, "admit_date", "2022-03-09")
    assert len(Episodes(same_day, stay_semantics)) == 3


def test_episodes_can_overlap(good_stays, stay_semantics):
    # the first stay ended on 2022-01-05
    overlap = _with(good_stays, "admit_date", "2022-01-03")
    assert len(Episodes(overlap, stay_semantics)) == 3


@each_child
def test_rows_can_be_repeated(good, child):
    cls, data, semantics = good[child]
    assert len(cls(pd.concat([data, data]), semantics)) == 6


@each_child
@pytest.mark.parametrize("column", ["hospital_id", "diagnosis"])
def test_defining_and_descriptor_columns_can_have_blanks(good, child, column):
    cls, data, semantics = good[child]
    records = cls(_with(data, column, None), semantics)
    assert list(records.data[column].isna()) == [False, True, False]
