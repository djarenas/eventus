"""CleaningStep and its children: rejections, merges, and changes."""
from __future__ import annotations

import dataclasses

import numpy as np
import pytest
import yaml

from eventus.reports import ChangeStep, MergeStep, RejectionStep
from eventus.reports.cleaning_step_base import CleaningStep

CHILDREN = [RejectionStep, MergeStep, ChangeStep]

all_classes = pytest.mark.parametrize("cls", CHILDREN)


@pytest.fixture
def good(good_rejection, good_merge, good_change):
    """The good arguments of each class."""
    return {
        RejectionStep: good_rejection,
        MergeStep: good_merge,
        ChangeStep: good_change,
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
        assert restated[f.name] == (f.type, f.default, f.default_factory)


@all_classes
def test_errors_from_the_parent_name_both_classes(good, cls):
    message = _fails(ValueError, cls, good[cls], rows_out=101)
    name = good[cls]["name"]
    assert message.startswith(
        f"[{cls.__name__}] Error: [CleaningStep] Error: in step '{name}': "
    )


# ── All three classes ─────────────────────────────────────────────────────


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
            for name in ("rows_in", "rows_out", "entities_in", "entities_out")
        ],
        (ChangeStep, "rows_changed"),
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
    message = _fails(ValueError, cls, good[cls], rows_out=101)
    assert "'rows_out' (101) must not be more than 'rows_in'" in message


@all_classes
def test_entities_cannot_be_added(good, cls):
    message = _fails(ValueError, cls, good[cls], entities_out=21)
    assert "'entities_out' (21) must not be more than 'entities_in'" in message


@all_classes
def test_each_entity_has_a_row_before(good, cls):
    message = _fails(ValueError, cls, good[cls], entities_in=101)
    assert "'entities_in' (101) must not be more than 'rows_in'" in message


def test_each_entity_has_a_row_after(good_rejection):
    message = _fails(
        ValueError,
        RejectionStep,
        good_rejection,
        rows_out=10,
        reasons={"null_start_date": 90},
    )
    assert (
        "'entities_out' (19) must not be more than 'rows_out' (10)"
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


@all_classes
def test_a_reason_cannot_have_more_rows_than_were_affected(good, cls):
    message = _fails(ValueError, cls, good[cls], reasons={"a_reason": 16})
    assert "'a_reason' (16) must not be more than 'rows_affected'" in message


@all_classes
def test_a_step_can_have_no_rows(cls):
    extra = {"rows_changed": 0} if cls is ChangeStep else {}
    step = cls(
        name="empty",
        rows_in=0,
        rows_out=0,
        entities_in=0,
        entities_out=0,
        **extra,
    )
    assert step.rows_affected == 0
    assert step.entities_lost == 0


@all_classes
def test_a_step_can_do_nothing(cls):
    extra = {"rows_changed": 0} if cls is ChangeStep else {}
    step = cls(
        name="nothing",
        rows_in=10,
        rows_out=10,
        entities_in=2,
        entities_out=2,
        **extra,
    )
    assert step.rows_affected == 0
    assert step.entities_lost == 0


@all_classes
def test_a_step_cannot_be_changed(good, cls):
    step = cls(**good[cls])
    with pytest.raises(dataclasses.FrozenInstanceError):
        step.rows_out = 50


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
    assert step.rows_affected == 5
    assert step.entities_lost == 1


def test_a_row_can_have_two_reasons(good_rejection):
    step = RejectionStep(**good_rejection)
    assert step.reasons == {"null_start_date": 3, "null_end_date": 4}
    assert step.rows_affected == 5


def test_every_row_can_be_rejected(good_rejection):
    good_rejection["rows_out"] = 0
    good_rejection["entities_out"] = 0
    good_rejection["reasons"] = {"null_start_date": 100}
    step = RejectionStep(**good_rejection)
    assert step.rows_affected == 100
    assert step.entities_lost == 20


@pytest.mark.parametrize("reasons, total", [({"null_date": 4}, 4), ({}, 0)])
def test_every_rejected_row_needs_a_reason(good_rejection, reasons, total):
    message = _fails(
        ValueError, RejectionStep, good_rejection, reasons=reasons
    )
    assert "in step 'start_and_end'" in message
    assert f"'reasons' explain {total} row(s), but 5 were affected" in message


# ── Merges ────────────────────────────────────────────────────────────────


def test_merged_rows(good_merge):
    step = MergeStep(**good_merge)
    assert step.rows_affected == 15
    assert step.entities_lost == 0


def test_merging_loses_no_entity(good_merge):
    message = _fails(ValueError, MergeStep, good_merge, entities_out=18)
    assert "in step 'merge'" in message
    assert (
        "'entities_out' (18) must be the same as 'entities_in' (19)"
        in message
    )


def test_merging_does_not_need_reasons(good_merge):
    assert MergeStep(**good_merge).reasons == {}
    step = MergeStep(**good_merge, reasons={"overlapping": 15})
    assert step.reasons == {"overlapping": 15}
    message = _fails(
        ValueError, MergeStep, good_merge, reasons={"overlapping": 14}
    )
    assert "'reasons' explain 14 row(s), but 15 were affected" in message


# ── Changes ───────────────────────────────────────────────────────────────


def test_changed_rows(good_change):
    step = ChangeStep(**good_change)
    assert step.rows_affected == 7
    assert step.entities_lost == 0


def test_changing_loses_no_row(good_change):
    message = _fails(ValueError, ChangeStep, good_change, rows_out=79)
    assert "in step 'causality'" in message
    assert "'rows_out' (79) must be the same as 'rows_in' (80)" in message


def test_changing_loses_no_entity(good_change):
    message = _fails(ValueError, ChangeStep, good_change, entities_out=18)
    assert (
        "'entities_out' (18) must be the same as 'entities_in' (19)"
        in message
    )


def test_no_more_rows_change_than_there_are(good_change):
    message = _fails(
        ValueError,
        ChangeStep,
        good_change,
        rows_changed=81,
        reasons={"end_before_start_swapped": 81},
    )
    assert (
        "'rows_changed' (81) must not be more than 'rows_in' (80)" in message
    )


def test_every_changed_row_needs_a_reason(good_change):
    message = _fails(ValueError, ChangeStep, good_change, reasons={})
    assert "'reasons' explain 0 row(s), but 7 were affected" in message


def test_only_changes_have_rows_changed(good_rejection, good_merge):
    with pytest.raises(TypeError, match="rows_changed"):
        RejectionStep(**good_rejection, rows_changed=1)
    with pytest.raises(TypeError, match="rows_changed"):
        MergeStep(**good_merge, rows_changed=1)


# ── Saving and printing ───────────────────────────────────────────────────


def test_convert_a_rejection_to_dict(good_rejection):
    assert RejectionStep(**good_rejection).convert_to_dict() == {
        "action": "rejected",
        "name": "start_and_end",
        "rows_in": 100,
        "rows_out": 95,
        "entities_in": 20,
        "entities_out": 19,
        "reasons": {"null_start_date": 3, "null_end_date": 4},
    }


def test_convert_a_merge_to_dict(good_merge):
    assert MergeStep(**good_merge).convert_to_dict() == {
        "action": "merged",
        "name": "merge",
        "rows_in": 95,
        "rows_out": 80,
        "entities_in": 19,
        "entities_out": 19,
        "settings": {"meaningful_gap_days": 1},
    }


def test_convert_a_change_to_dict(good_change):
    assert ChangeStep(**good_change).convert_to_dict() == {
        "action": "changed",
        "name": "causality",
        "rows_in": 80,
        "rows_out": 80,
        "entities_in": 19,
        "entities_out": 19,
        "rows_changed": 7,
        "reasons": {"end_before_start_swapped": 7},
        "settings": {"causality_check": "swap"},
    }


def test_counts_from_pandas_can_be_saved():
    step = ChangeStep(
        name="causality",
        rows_in=np.int64(10),
        rows_out=np.int64(10),
        entities_in=np.int64(3),
        entities_out=np.int64(3),
        rows_changed=np.int64(4),
        reasons={"end_before_start_swapped": np.int64(4)},
    )
    saved = yaml.safe_dump(step.convert_to_dict(), sort_keys=False)
    assert saved == (
        "action: changed\n"
        "name: causality\n"
        "rows_in: 10\n"
        "rows_out: 10\n"
        "entities_in: 3\n"
        "entities_out: 3\n"
        "reasons:\n"
        "  end_before_start_swapped: 4\n"
        "rows_changed: 4\n"
    )


def test_repr():
    step = RejectionStep(
        name="entity_id",
        rows_in=11500,
        rows_out=11385,
        entities_in=795,
        entities_out=795,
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


def test_repr_says_what_happened(good_merge, good_change):
    merge = repr(MergeStep(**good_merge))
    assert merge.startswith("MergeStep(\n")
    assert "  merged   : 15 rows\n" in merge
    change = repr(ChangeStep(**good_change))
    assert change.startswith("ChangeStep(\n")
    assert "  changed  : 7 rows\n" in change
