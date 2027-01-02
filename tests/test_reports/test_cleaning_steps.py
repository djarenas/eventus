"""CleaningStep and its children: each thing that a step can do."""
from __future__ import annotations

import dataclasses

import numpy as np
import pytest
import yaml

from eventus.reports import (
    ChangeStep,
    DropColumnsStep,
    FilterStep,
    MergeStep,
    RejectionStep
)
from eventus.reports.cleaning_step_base import CleaningStep

CHILDREN = [
    RejectionStep, MergeStep, ChangeStep, DropColumnsStep, FilterStep
]

# What each class needs besides the counts, when nothing was found
NOTHING_FOUND = {
    ChangeStep: {"n_rows_changed": 0},
    DropColumnsStep: {"columns_dropped": []},
}

all_classes = pytest.mark.parametrize("cls", CHILDREN)


@pytest.fixture
def good(
    good_rejection, good_merge, good_change, good_drop_columns, good_filter
):
    """The good arguments of each class."""
    return {
        RejectionStep: good_rejection,
        MergeStep: good_merge,
        ChangeStep: good_change,
        DropColumnsStep: good_drop_columns,
        FilterStep: good_filter,
    }


def _fails(error_type, cls, arguments, **changes) -> str:
    """Check that the step cannot be created, and return the message."""
    with pytest.raises(error_type) as error:
        cls(**{**arguments, **changes})
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    return message


# ── The parent ────────────────────────────────────────────────────────────


def test_parent_cannot_be_created(good_rejection):
    with pytest.raises(TypeError) as error:
        CleaningStep(**good_rejection)
    for cls in CHILDREN:
        assert cls.__name__ in str(error.value)


@all_classes
def test_children_repeat_the_inherited_fields_as_they_are(cls):
    """Children restate them for the reader; they must not drift apart."""
    restated = {
        f.name: (f.type, f.default, f.default_factory)
        for f in dataclasses.fields(cls)
    }
    for f in dataclasses.fields(CleaningStep):
        assert f.name in cls.__annotations__
        if cls is DropColumnsStep and f.name == "reasons":
            # always empty, so there is no need to give them
            assert restated["reasons"][2] is dict
            continue
        assert restated[f.name] == (f.type, f.default, f.default_factory)


@all_classes
def test_errors_from_the_parent_name_both_classes(good, cls):
    message = _fails(ValueError, cls, good[cls], n_rows_out=101)
    name = good[cls]["name"]
    assert message.startswith(
        f"[{cls.__name__}] Error: [CleaningStep] Error: in step '{name}': "
    )


# ── All the classes ───────────────────────────────────────────────────────


@all_classes
def test_arguments_must_be_named(cls):
    with pytest.raises(TypeError, match="positional"):
        cls("merge", 95, 80, 19, 19)


@all_classes
@pytest.mark.parametrize("bad", ["", "  ", None, 5])
def test_name_must_be_text(good, cls, bad):
    message = _fails(ValueError, cls, good[cls], name=bad)
    assert "'name' must be a non-empty string" in message


all_counts = pytest.mark.parametrize(
    "cls, name",
    [
        *[
            (cls, name)
            for cls in CHILDREN
            for name in (
                "n_rows_in", "n_rows_out", "n_entities_in", "n_entities_out"
            )
        ],
        (ChangeStep, "n_rows_changed"),
    ],
)


@all_counts
@pytest.mark.parametrize("bad", [5.0, "5", None, True])
def test_counts_must_be_whole_numbers(good, cls, name, bad):
    message = _fails(TypeError, cls, good[cls], **{name: bad})
    assert f"'{name}' must be a whole number" in message


@all_counts
def test_counts_must_not_be_negative(good, cls, name):
    message = _fails(ValueError, cls, good[cls], **{name: -1})
    assert f"'{name}' must not be negative" in message


@all_classes
def test_rows_cannot_be_added(good, cls):
    message = _fails(ValueError, cls, good[cls], n_rows_out=101)
    assert "'n_rows_out' (101) must not be more than 'n_rows_in'" in message


@all_classes
def test_entities_cannot_be_added(good, cls):
    message = _fails(ValueError, cls, good[cls], n_entities_out=21)
    assert (
        "'n_entities_out' (21) must not be more than 'n_entities_in'"
        in message
    )


@all_classes
def test_each_entity_has_a_row_before(good, cls):
    message = _fails(ValueError, cls, good[cls], n_entities_in=101)
    assert "'n_entities_in' (101) must not be more than 'n_rows_in'" in message


def test_each_entity_has_a_row_after(good_rejection):
    message = _fails(
        ValueError,
        RejectionStep,
        good_rejection,
        n_rows_out=10,
        reasons={"null_start_date": 90},
    )
    assert (
        "'n_entities_out' (19) must not be more than 'n_rows_out' (10)"
        in message
    )


@all_classes
@pytest.mark.parametrize("name", ["reasons", "settings"])
@pytest.mark.parametrize("bad", [None, ["a"], "a"])
def test_reasons_and_settings_must_be_dictionaries(good, cls, name, bad):
    message = _fails(TypeError, cls, good[cls], **{name: bad})
    assert f"'{name}' must be a dictionary" in message


@all_classes
@pytest.mark.parametrize("name", ["reasons", "settings"])
@pytest.mark.parametrize("bad", ["", 5, None])
def test_reasons_and_settings_have_text_keys(good, cls, name, bad):
    message = _fails(TypeError, cls, good[cls], **{name: {bad: 5}})
    assert f"the keys of '{name}' must be non-empty strings" in message


@all_classes
@pytest.mark.parametrize("bad", [5.0, "5", None, True])
def test_reasons_are_counted_in_whole_numbers(good, cls, bad):
    message = _fails(TypeError, cls, good[cls], reasons={"a_reason": bad})
    assert "'a_reason' must be a whole number" in message


@pytest.mark.parametrize("cls", [RejectionStep, ChangeStep])
def test_a_reason_cannot_have_more_rows_than_were_affected(good, cls):
    message = _fails(ValueError, cls, good[cls], reasons={"a_reason": 16})
    assert "'a_reason' (16) must not be more than 'n_rows_affected'" in message


@pytest.mark.parametrize(
    "cls", [RejectionStep, MergeStep, ChangeStep, FilterStep]
)
def test_reasons_must_be_given(good, cls):
    del good[cls]["reasons"]
    with pytest.raises(TypeError, match="reasons"):
        cls(**good[cls])


@all_classes
def test_a_step_can_have_no_rows(cls):
    step = cls(
        name="empty",
        reasons={},
        n_rows_in=0,
        n_rows_out=0,
        n_entities_in=0,
        n_entities_out=0,
        **NOTHING_FOUND.get(cls, {}),
    )
    assert step.n_rows_affected == 0
    assert step.n_entities_lost == 0


@all_classes
def test_a_step_can_do_nothing(cls):
    step = cls(
        name="nothing",
        reasons={},
        n_rows_in=10,
        n_rows_out=10,
        n_entities_in=2,
        n_entities_out=2,
        **NOTHING_FOUND.get(cls, {}),
    )
    assert step.n_rows_affected == 0
    assert step.n_entities_lost == 0


@all_classes
def test_a_step_cannot_be_changed(good, cls):
    step = cls(**good[cls])
    with pytest.raises(dataclasses.FrozenInstanceError):
        step.n_rows_out = 50


def test_a_step_keeps_its_own_copies(good_change):
    good_change["settings"] = {"limits": ["2010-01-01"]}
    step = ChangeStep(**good_change)
    good_change["reasons"]["end_before_start_swapped"] = 1
    good_change["settings"]["limits"].append("2020-01-01")
    as_dict = step.convert_to_dict()
    as_dict["reasons"]["end_before_start_swapped"] = 1
    as_dict["settings"]["limits"].append("2020-01-01")
    assert step.reasons == {"end_before_start_swapped": 7}
    assert step.settings == {"limits": ["2010-01-01"]}


# ── Rejections ────────────────────────────────────────────────────────────


def test_rejected_rows_and_lost_entities(good_rejection):
    step = RejectionStep(**good_rejection)
    assert step.n_rows_affected == 5
    assert step.n_entities_lost == 1


def test_a_row_can_have_two_reasons(good_rejection):
    step = RejectionStep(**good_rejection)
    assert step.reasons == {"null_start_date": 3, "null_end_date": 4}
    assert step.n_rows_affected == 5


def test_every_row_can_be_rejected(good_rejection):
    good_rejection["n_rows_out"] = 0
    good_rejection["n_entities_out"] = 0
    good_rejection["reasons"] = {"null_start_date": 100}
    step = RejectionStep(**good_rejection)
    assert step.n_rows_affected == 100
    assert step.n_entities_lost == 20


@pytest.mark.parametrize("reasons, total", [({"null_date": 4}, 4), ({}, 0)])
def test_every_rejected_row_needs_a_reason(good_rejection, reasons, total):
    message = _fails(
        ValueError, RejectionStep, good_rejection, reasons=reasons
    )
    assert "in step 'missing_dates'" in message
    assert f"'reasons' explain {total} row(s), but 5 were affected" in message


# ── Filters ───────────────────────────────────────────────────────────────


def test_rows_left_out_and_lost_entities(good_filter):
    step = FilterStep(**good_filter)
    assert step.n_rows_affected == 15
    assert step.n_entities_lost == 2


def test_every_row_can_be_left_out(good_filter):
    good_filter["n_rows_out"] = 0
    good_filter["n_entities_out"] = 0
    good_filter["reasons"] = {"before": 95}
    step = FilterStep(**good_filter)
    assert step.n_rows_affected == 95
    assert step.n_entities_lost == 19


@pytest.mark.parametrize(
    "reasons, total",
    [
        ({"before": 9}, 9),               # 6 rows have no reason
        ({"before": 9, "after": 7}, 16),  # one row has two
        ({}, 0),
    ],
)
def test_every_row_left_out_has_exactly_one_reason(
    good_filter, reasons, total
):
    message = _fails(ValueError, FilterStep, good_filter, reasons=reasons)
    assert "in step 'keep_dates'" in message
    assert (
        f"'the sum of the reasons' ({total}) must be the same as "
        f"'n_rows_affected' (15)" in message
    )


# ── Merges ────────────────────────────────────────────────────────────────


def test_merged_rows(good_merge):
    step = MergeStep(**good_merge)
    assert step.n_rows_affected == 15
    assert step.n_entities_lost == 0


def test_merging_loses_no_entity(good_merge):
    message = _fails(ValueError, MergeStep, good_merge, n_entities_out=18)
    assert "in step 'close_in_time'" in message
    assert (
        "'n_entities_out' (18) must be the same as 'n_entities_in' (19)"
        in message
    )


@pytest.mark.parametrize("n_rows", [14, 16])
def test_every_merged_row_has_exactly_one_reason(good_merge, n_rows):
    message = _fails(
        ValueError,
        MergeStep,
        good_merge,
        reasons={"overlapping": n_rows},
        reasons_by_column={},
    )
    assert (
        f"'the sum of the reasons' ({n_rows}) must be the same as "
        f"'n_rows_affected' (15)" in message
    )


def test_merges_can_be_counted_by_column(good_merge):
    step = MergeStep(**good_merge)
    assert step.reasons == {"overlapping": 9, "same_day": 6}
    assert step.reasons_by_column == {
        "hospital_id": {
            "A": {"overlapping": 9, "same_day": 2},
            "B": {"same_day": 4},
        },
    }


def test_merges_do_not_need_columns(good_merge):
    del good_merge["reasons_by_column"]
    assert MergeStep(**good_merge).reasons_by_column == {}


def test_each_column_is_counted_on_its_own(good_merge):
    good_merge["reasons_by_column"]["unit"] = {
        "icu": {"overlapping": 9, "same_day": 6}
    }
    step = MergeStep(**good_merge)
    assert list(step.reasons_by_column) == ["hospital_id", "unit"]


@pytest.mark.parametrize(
    "values, expected",
    [
        # too few
        (
            {"A": {"overlapping": 8, "same_day": 6}},
            "'overlapping in hospital_id' (8) must be the same as "
            "'overlapping in reasons' (9)",
        ),
        # too many
        (
            {"A": {"overlapping": 9, "same_day": 6}, "B": {"same_day": 1}},
            "'same_day in hospital_id' (7) must be the same as "
            "'same_day in reasons' (6)",
        ),
        # one reason is not there
        (
            {"A": {"overlapping": 9}},
            "'same_day in hospital_id' (0) must be the same as "
            "'same_day in reasons' (6)",
        ),
        # one reason is new
        (
            {"A": {"overlapping": 9, "same_day": 6, "adjacent": 1}},
            "'adjacent in hospital_id' (1) must be the same as "
            "'adjacent in reasons' (0)",
        ),
    ],
)
def test_the_values_of_a_column_add_up(good_merge, values, expected):
    message = _fails(
        ValueError,
        MergeStep,
        good_merge,
        reasons_by_column={"hospital_id": values},
    )
    assert "in step 'close_in_time'" in message
    assert expected in message


@pytest.mark.parametrize(
    "bad, name",
    [
        (["hospital_id"], "reasons_by_column"),
        ({"hospital_id": ["A"]}, "hospital_id"),
        ({"hospital_id": {"A": 15}}, "hospital_id A"),
    ],
)
def test_reasons_by_column_are_dictionaries(good_merge, bad, name):
    message = _fails(
        TypeError, MergeStep, good_merge, reasons_by_column=bad
    )
    assert f"'{name}' must be a dictionary" in message


@pytest.mark.parametrize("bad", [9.0, "9", None, True])
def test_reasons_by_column_are_counted_in_whole_numbers(good_merge, bad):
    good_merge["reasons_by_column"]["hospital_id"]["A"]["overlapping"] = bad
    message = _fails(TypeError, MergeStep, good_merge)
    assert "'hospital_id A, overlapping' must be a whole number" in message


def test_only_merges_have_reasons_by_column(good_rejection, good_change):
    with pytest.raises(TypeError, match="reasons_by_column"):
        RejectionStep(**good_rejection, reasons_by_column={})
    with pytest.raises(TypeError, match="reasons_by_column"):
        ChangeStep(**good_change, reasons_by_column={})


def test_a_merge_keeps_its_own_copy_of_the_columns(good_merge):
    step = MergeStep(**good_merge)
    good_merge["reasons_by_column"]["hospital_id"]["A"]["overlapping"] = 1
    as_dict = step.convert_to_dict()
    as_dict["reasons_by_column"]["hospital_id"]["A"]["overlapping"] = 1
    assert step.reasons_by_column["hospital_id"]["A"]["overlapping"] == 9


# ── Changes ───────────────────────────────────────────────────────────────


def test_changed_rows(good_change):
    step = ChangeStep(**good_change)
    assert step.n_rows_affected == 7
    assert step.n_entities_lost == 0


def test_changing_loses_no_row(good_change):
    message = _fails(ValueError, ChangeStep, good_change, n_rows_out=79)
    assert "in step 'causality'" in message
    assert "'n_rows_out' (79) must be the same as 'n_rows_in' (80)" in message


def test_changing_loses_no_entity(good_change):
    message = _fails(ValueError, ChangeStep, good_change, n_entities_out=18)
    assert (
        "'n_entities_out' (18) must be the same as 'n_entities_in' (19)"
        in message
    )


def test_no_more_rows_change_than_there_are(good_change):
    message = _fails(
        ValueError,
        ChangeStep,
        good_change,
        n_rows_changed=81,
        reasons={"end_before_start_swapped": 81},
    )
    assert (
        "'n_rows_changed' (81) must not be more than 'n_rows_in' (80)"
        in message
    )


def test_every_changed_row_needs_a_reason(good_change):
    message = _fails(ValueError, ChangeStep, good_change, reasons={})
    assert "'reasons' explain 0 row(s), but 7 were affected" in message


def test_only_changes_have_rows_changed(good_rejection, good_merge):
    with pytest.raises(TypeError, match="n_rows_changed"):
        RejectionStep(**good_rejection, n_rows_changed=1)
    with pytest.raises(TypeError, match="n_rows_changed"):
        MergeStep(**good_merge, n_rows_changed=1)


# ── Dropped columns ───────────────────────────────────────────────────────


def test_dropped_columns(good_drop_columns):
    step = DropColumnsStep(**good_drop_columns)
    assert step.columns_dropped == ["insurer", "notes"]
    assert step.reasons == {}
    # it is about columns: nothing happened to any row
    assert step.n_rows_affected == 0
    assert step.n_entities_lost == 0


@pytest.mark.parametrize(
    "name, expected",
    [
        ("n_rows_out", "'n_rows_out' (94) must be the same as 'n_rows_in'"),
        (
            "n_entities_out",
            "'n_entities_out' (18) must be the same as 'n_entities_in'",
        ),
    ],
)
def test_dropping_columns_loses_nothing(good_drop_columns, name, expected):
    one_less = good_drop_columns[name] - 1
    message  = _fails(
        ValueError, DropColumnsStep, good_drop_columns, **{name: one_less}
    )
    assert expected in message


def test_dropping_columns_has_no_reasons(good_drop_columns):
    message = _fails(
        ValueError, DropColumnsStep, good_drop_columns, reasons={"a": 1}
    )
    assert "'reasons' must be empty" in message


@pytest.mark.parametrize("bad", ["notes", None, ("notes",), {"notes": 1}])
def test_dropped_columns_must_be_a_list(good_drop_columns, bad):
    message = _fails(
        TypeError, DropColumnsStep, good_drop_columns, columns_dropped=bad
    )
    assert "'columns_dropped' must be of type list" in message


@pytest.mark.parametrize("bad", [5, None, ["notes"]])
def test_dropped_columns_are_text(good_drop_columns, bad):
    message = _fails(
        TypeError,
        DropColumnsStep,
        good_drop_columns,
        columns_dropped=["insurer", bad],
    )
    assert "'columns_dropped' must be a list of text" in message


def test_a_step_keeps_its_own_list_of_columns(good_drop_columns):
    step = DropColumnsStep(**good_drop_columns)
    good_drop_columns["columns_dropped"].append("other")
    step.convert_to_dict()["columns_dropped"].append("other")
    assert step.columns_dropped == ["insurer", "notes"]


# ── Saving and printing ───────────────────────────────────────────────────


def test_convert_a_rejection_to_dict(good_rejection):
    assert RejectionStep(**good_rejection).convert_to_dict() == {
        "action": "rejected",
        "name": "missing_dates",
        "n_rows_in": 100,
        "n_rows_out": 95,
        "n_entities_in": 20,
        "n_entities_out": 19,
        "reasons": {"null_start_date": 3, "null_end_date": 4},
    }


def test_convert_a_filter_to_dict(good_filter):
    assert FilterStep(**good_filter).convert_to_dict() == {
        "action": "left out",
        "name": "keep_dates",
        "n_rows_in": 95,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 17,
        "reasons": {"before": 9, "after": 6},
        "settings": {"start": "2022-01-01", "end": "2022-12-31"},
    }


def test_convert_a_merge_to_dict(good_merge):
    assert MergeStep(**good_merge).convert_to_dict() == {
        "action": "merged",
        "name": "close_in_time",
        "n_rows_in": 95,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "reasons": {"overlapping": 9, "same_day": 6},
        "settings": {"meaningful_gap_days": 1},
        "reasons_by_column": {
            "hospital_id": {
                "A": {"overlapping": 9, "same_day": 2},
                "B": {"same_day": 4},
            },
        },
    }


def test_convert_a_change_to_dict(good_change):
    assert ChangeStep(**good_change).convert_to_dict() == {
        "action": "changed",
        "name": "causality",
        "n_rows_in": 80,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "n_rows_changed": 7,
        "reasons": {"end_before_start_swapped": 7},
        "settings": {"causality_errors": "swap"},
    }


def test_convert_dropped_columns_to_dict(good_drop_columns):
    assert DropColumnsStep(**good_drop_columns).convert_to_dict() == {
        "action": "dropped",
        "name": "columns_not_in_semantics",
        "n_rows_in": 95,
        "n_rows_out": 95,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "settings": {"drop_columns_not_in_semantics": True},
        "columns_dropped": ["insurer", "notes"],
    }


def test_counts_from_pandas_can_be_saved():
    step = ChangeStep(
        name="causality",
        n_rows_in=np.int64(10),
        n_rows_out=np.int64(10),
        n_entities_in=np.int64(3),
        n_entities_out=np.int64(3),
        n_rows_changed=np.int64(4),
        reasons={"end_before_start_swapped": np.int64(4)},
    )
    saved = yaml.safe_dump(step.convert_to_dict(), sort_keys=False)
    assert saved == (
        "action: changed\n"
        "name: causality\n"
        "n_rows_in: 10\n"
        "n_rows_out: 10\n"
        "n_entities_in: 3\n"
        "n_entities_out: 3\n"
        "reasons:\n"
        "  end_before_start_swapped: 4\n"
        "n_rows_changed: 4\n"
    )


def test_merges_counted_by_pandas_can_be_saved():
    step = MergeStep(
        name="close_in_time",
        n_rows_in=10,
        n_rows_out=8,
        n_entities_in=3,
        n_entities_out=3,
        reasons={"overlapping": np.int64(2)},
        reasons_by_column={"unit": {"icu": {"overlapping": np.int64(2)}}},
    )
    saved = yaml.safe_dump(step.convert_to_dict(), sort_keys=False)
    assert saved.endswith(
        "reasons_by_column:\n  unit:\n    icu:\n      overlapping: 2\n"
    )


def test_repr():
    step = RejectionStep(
        name="entity_id",
        n_rows_in=11500,
        n_rows_out=11385,
        n_entities_in=795,
        n_entities_out=795,
        reasons={"null_entity_id": 115},
    )
    assert repr(step) == (
        "RejectionStep(\n"
        "  name     : 'entity_id'\n"
        "  rejected : 115 rows\n"
        "  rows     : 11,500 -> 11,385\n"
        "  entities : 795 -> 795\n"
        "  reasons  : {'null_entity_id': 115}\n"
        "  settings : {}\n"
        ")"
    )


def test_repr_says_what_happened(good_merge, good_change, good_filter):
    merge = repr(MergeStep(**good_merge))
    assert merge.startswith("MergeStep(\n")
    assert "  merged   : 15 rows\n" in merge
    change = repr(ChangeStep(**good_change))
    assert change.startswith("ChangeStep(\n")
    assert "  changed  : 7 rows\n" in change
    left_out = repr(FilterStep(**good_filter))
    assert left_out.startswith("FilterStep(\n")
    assert "  left out : 15 rows\n" in left_out


def test_repr_of_dropped_columns(good_drop_columns):
    assert repr(DropColumnsStep(**good_drop_columns)) == (
        "DropColumnsStep(\n"
        "  name     : 'columns_not_in_semantics'\n"
        "  dropped  : ['insurer', 'notes']\n"
        "  rows     : 95\n"
        "  entities : 19\n"
        "  settings : {'drop_columns_not_in_semantics': True}\n"
        ")"
    )


# ── In a printed report ───────────────────────────────────────────────────


def test_print_a_rejection(good_rejection):
    step = RejectionStep(**good_rejection)
    # the reason with the most rows goes first
    assert step.format_for_report(1000, "patients") == (
        "missing_dates\n"
        "  rejected: 5 rows (0.5% of raw data)\n"
        "    null_end_date: 4\n"
        "    null_start_date: 3\n"
        "  left: 95 rows, 19 patients"
    )


def test_print_a_filter(good_filter):
    step = FilterStep(**good_filter)
    assert step.format_for_report(100, "patients") == (
        "keep_dates\n"
        "  rule: start = 2022-01-01\n"
        "  rule: end = 2022-12-31\n"
        "  left out: 15 rows (15.0% of raw data)\n"
        "    before: 9\n"
        "    after: 6\n"
        "  left: 80 rows, 17 patients"
    )


def test_print_a_merge(good_merge):
    step = MergeStep(**good_merge)
    assert step.format_for_report(100, "patients") == (
        "close_in_time\n"
        "  rule: meaningful_gap_days = 1\n"
        "  merged: 15 rows (15.0% of raw data)\n"
        "    overlapping: 9\n"
        "    same_day: 6\n"
        "  by hospital_id: 2 values, see the YAML\n"
        "  left: 80 rows, 19 patients"
    )


def test_print_a_change(good_change):
    step = ChangeStep(**good_change)
    assert step.format_for_report(100, "patients") == (
        "causality\n"
        "  rule: causality_errors = swap\n"
        "  changed: 7 rows (7.0% of raw data)\n"
        "    end_before_start_swapped: 7\n"
        "  left: 80 rows, 19 patients"
    )


def test_print_dropped_columns(good_drop_columns):
    step = DropColumnsStep(**good_drop_columns)
    assert step.format_for_report(100, "patients") == (
        "columns_not_in_semantics\n"
        "  rule: drop_columns_not_in_semantics = True\n"
        "  dropped: 2 columns\n"
        "    insurer\n"
        "    notes\n"
        "  left: 95 rows, 19 patients"
    )


@pytest.mark.parametrize(
    "columns, expected",
    [
        ([], "  none found"),
        (["a"], "  dropped: 1 column\n    a\n  left: "),
        (list("abcde"), "    d\n    e\n  left: "),
        (
            list("abcdefg"),
            "  dropped: 7 columns\n    a\n    b\n    c\n    d\n    e\n"
            "    and 2 more, see the YAML\n  left: ",
        ),
    ],
)
def test_only_five_columns_are_printed(good_drop_columns, columns, expected):
    good_drop_columns["columns_dropped"] = columns
    step = DropColumnsStep(**good_drop_columns)
    assert expected in step.format_for_report(100, "patients")


def test_a_step_that_found_nothing_still_says_its_rules(good_change):
    good_change["n_rows_changed"] = 0
    good_change["reasons"] = {}
    good_change["settings"] = {
        "date_floor": "2010-01-01", "date_ceiling": "2020-12-31"
    }
    assert ChangeStep(**good_change).format_for_report(100, "patients") == (
        "causality\n"
        "  rule: date_floor = 2010-01-01\n"
        "  rule: date_ceiling = 2020-12-31\n"
        "  none found"
    )


def test_a_step_that_found_nothing_and_has_no_rules(good_change):
    good_change["n_rows_changed"] = 0
    good_change["reasons"] = {}
    good_change["settings"] = {}
    step = ChangeStep(**good_change)
    assert step.format_for_report(100, "patients") == "causality: none found"


def test_only_five_reasons_are_printed():
    reasons = {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "f": 6}
    arguments = {
        "name": "many",
        "n_rows_in": 1021,
        "n_rows_out": 1000,
        "n_entities_in": 9,
        "n_entities_out": 9,
    }
    printed = RejectionStep(
        **arguments, reasons=reasons
    ).format_for_report(1021, "patients")
    assert (
        "    f: 6\n    e: 5\n    d: 4\n    c: 3\n    b: 2\n"
        "    and 1 more, see the YAML\n" in printed
    )
    assert "    a: 1" not in printed
    del reasons["a"]
    printed = RejectionStep(
        **{**arguments, "n_rows_out": 1001}, reasons=reasons
    ).format_for_report(1021, "patients")
    assert "more, see the YAML" not in printed


def test_values_with_no_merges_are_not_counted(good_merge):
    good_merge["reasons_by_column"]["hospital_id"] = {
        "A": {"overlapping": 9, "same_day": 6},
        "B": {"overlapping": 0},
        "C": {},
    }
    printed = MergeStep(**good_merge).format_for_report(100, "patients")
    assert "  by hospital_id: 1 value, see the YAML\n" in printed


def test_one_row_is_not_rows():
    step = RejectionStep(
        name="missing_dates",
        n_rows_in=2,
        n_rows_out=1,
        n_entities_in=2,
        n_entities_out=1,
        reasons={"null_date": 1},
    )
    printed = step.format_for_report(2, "patients")
    assert "rejected: 1 row (50.0% of raw data)" in printed
    assert "left: 1 row, 1 patients" in printed


# ── Merged rows with something missing ────────────────────────────────────


def test_incomplete_by_column(good_merge):
    assert MergeStep(**good_merge).incomplete_by_column == {}
    good_merge["incomplete_by_column"] = {"bmi": 1, "dx": 1_200}
    good_merge.update(n_rows_in=2_080, reasons={"overlapping": 2_000})
    del good_merge["reasons_by_column"]
    step = MergeStep(**good_merge)
    assert step.convert_to_dict()["incomplete_by_column"] == {
        "bmi": 1, "dx": 1_200
    }
    printed = step.format_for_report(2_080, "patients")
    assert (
        "    overlapping: 2,000\n"
        "  incomplete: bmi in 1 merged row\n"
        "  incomplete: dx in 1,200 merged rows\n"
        "  left: "
    ) in printed


def test_a_merge_keeps_its_own_copy_of_what_is_incomplete(good_merge):
    counts = {"bmi": 1}
    step   = MergeStep(**good_merge, incomplete_by_column=counts)
    counts["bmi"] = 5
    assert step.incomplete_by_column == {"bmi": 1}


@pytest.mark.parametrize(
    "bad, error_type",
    [
        (["bmi"], TypeError),
        ({1: 1}, TypeError),
        ({"bmi": 1.5}, TypeError),
        ({"bmi": -1}, ValueError),
        # 15 rows were merged into others
        ({"bmi": 16}, ValueError),
    ],
)
def test_incomplete_rows_are_counts(good_merge, bad, error_type):
    _fails(error_type, MergeStep, good_merge, incomplete_by_column=bad)
