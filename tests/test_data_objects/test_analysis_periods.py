"""
What AnalysisPeriods checks for itself: its columns, its dates, blanks,
that no period starts after it ends, and one row per entity.

Each test breaks one cell of the good data, or one column.
"""
from __future__ import annotations

import dataclasses

import pandas as pd
import pytest

from eventus.data_objects.analysis_periods import AnalysisPeriods

each_date_column = pytest.mark.parametrize(
    "column", ["analysis_start", "analysis_end"]
)

HINT = "Fix or remove these rows first."


def _with(data, column, value, row=1):
    """The data with one cell changed, whatever its type."""
    data[column] = data[column].astype(object)
    data.loc[row, column] = value
    return data


# ── Good data ─────────────────────────────────────────────────────────────


def test_each_entity_keeps_its_own_dates(good_periods, period_semantics):
    periods = AnalysisPeriods(good_periods, period_semantics).data
    assert list(periods["analysis_start"].astype(str)) == [
        "2022-01-01", "2022-02-01", "2022-03-01"
    ]
    assert list(periods["analysis_end"].astype(str)) == [
        "2022-12-31", "2022-06-30", "2022-03-11"
    ]
    assert periods["analysis_start"].dtype == "datetime64[s]"
    assert periods["analysis_end"].dtype == "datetime64[s]"


def test_a_period_can_be_one_day(good_periods, period_semantics):
    one_day = _with(good_periods, "analysis_start", "2022-06-30")
    assert len(AnalysisPeriods(one_day, period_semantics)) == 3


# ── The right semantics and columns ───────────────────────────────────────


def test_it_needs_analysis_period_semantics(good_periods, stay_semantics):
    # the stays have the same kind of columns, but describe episodes
    semantics = dataclasses.replace(
        stay_semantics,
        start_time_col="analysis_start",
        end_time_col="analysis_end",
        also_defined_by=None,
        descriptor_cols=None,
    )
    with pytest.raises(TypeError) as error:
        AnalysisPeriods(good_periods, semantics)
    assert str(error.value) == (
        "[AnalysisPeriods] Error: semantics must be of type "
        "AnalysisPeriodSemantics, got EpisodeSemantics"
    )


@each_date_column
def test_a_date_column_is_missing(good_periods, period_semantics, column):
    with pytest.raises(ValueError) as error:
        AnalysisPeriods(good_periods.drop(columns=column), period_semantics)
    assert str(error.value).startswith(
        f"[AnalysisPeriods] Error: missing required columns: ['{column}']"
    )


# ── Dates and blanks ──────────────────────────────────────────────────────


@each_date_column
@pytest.mark.parametrize("bad", ["01/02/2022", "2022-02-30", "soon"])
def test_one_date_in_the_wrong_format(
    good_periods, period_semantics, column, bad
):
    with pytest.raises(ValueError) as error:
        AnalysisPeriods(_with(good_periods, column, bad), period_semantics)
    assert str(error.value) == (
        f"[AnalysisPeriods] Error: '{column}' has 1 date(s) not written "
        f"like '2022-01-31', e.g. '{bad}'. {HINT}"
    )


@each_date_column
def test_one_date_is_a_number(good_periods, period_semantics, column):
    bad = _with(good_periods, column, 20220301)
    with pytest.raises(TypeError) as error:
        AnalysisPeriods(bad, period_semantics)
    assert str(error.value).startswith(
        f"[AnalysisPeriods] Error: '{column}' must have dates, "
        f"got int 20220301"
    )


@each_date_column
def test_one_date_is_blank(good_periods, period_semantics, column):
    with pytest.raises(ValueError) as error:
        AnalysisPeriods(_with(good_periods, column, None), period_semantics)
    assert str(error.value) == (
        f"[AnalysisPeriods] Error: '{column}' contains 1 null value(s). "
        f"Example entity IDs: [2]. {HINT}"
    )


def test_one_entity_id_is_blank(good_periods, period_semantics):
    bad = _with(good_periods, "patient_id", None)
    with pytest.raises(ValueError) as error:
        AnalysisPeriods(bad, period_semantics)
    assert str(error.value) == (
        f"[AnalysisPeriods] Error: 'patient_id' contains 1 null value(s). "
        f"{HINT}"
    )


@pytest.mark.filterwarnings("ignore:.*not used yet")
@each_date_column
def test_times_are_kept_when_the_resolution_asks_for_them(
    good_periods, period_semantics, column
):
    to_the_minute = dataclasses.replace(
        period_semantics, time_resolution="minute"
    )
    for name in ["analysis_start", "analysis_end"]:
        good_periods[name] = good_periods[name] + " 10:45"
    kept = AnalysisPeriods(good_periods, to_the_minute).data[column]
    assert all(text.endswith(" 10:45:00") for text in kept.astype(str))


# ── Causality, one row per entity, and at least one entity ────────────────


def test_one_period_starts_after_it_ends(good_periods, period_semantics):
    # this period ends on 2022-06-30
    bad = _with(good_periods, "analysis_start", "2022-07-01")
    with pytest.raises(ValueError) as error:
        AnalysisPeriods(bad, period_semantics)
    message = str(error.value)
    assert message.startswith(
        "[AnalysisPeriods] Error: 1 row(s) violate causality"
    )
    assert "2022-07-01" in message and "2022-06-30" in message
    assert message.endswith(HINT)


def test_one_entity_has_two_periods(good_periods, period_semantics):
    bad = _with(good_periods, "patient_id", 3)
    with pytest.raises(ValueError) as error:
        AnalysisPeriods(bad, period_semantics)
    assert str(error.value) == (
        "[AnalysisPeriods] Error: entity_id_col 'patient_id' must be unique "
        "across all rows. Duplicate entities found: [3]"
    )


def test_no_entities(good_periods, period_semantics):
    with pytest.raises(ValueError) as error:
        AnalysisPeriods(good_periods.iloc[:0], period_semantics)
    assert str(error.value) == (
        "[AnalysisPeriods] Error: data has no rows, so there is nothing to "
        "analyze."
    )


def test_one_entity_is_enough(good_periods, period_semantics):
    assert len(AnalysisPeriods(good_periods.iloc[:1], period_semantics)) == 1


# ── Name, how it was built, description, copying, and printing ────────────


def test_the_name_comes_from_the_semantics(good_periods, period_semantics):
    periods = AnalysisPeriods(good_periods, period_semantics)
    assert periods.identity == "medicaid_2022"


def test_the_name_when_the_semantics_has_none(good_periods, period_semantics):
    unnamed = dataclasses.replace(period_semantics, identity=None)
    assert AnalysisPeriods(good_periods, unnamed).identity == "general_entity"


def test_how_built_and_description(good_periods, period_semantics):
    periods = AnalysisPeriods(good_periods, period_semantics)
    assert periods.how_built == "given directly"
    assert periods.description is None

    explained = AnalysisPeriods(
        good_periods, period_semantics, description="Years with coverage"
    )
    assert explained.how_built == "given directly"
    assert explained.description == "Years with coverage"


def test_a_copy_remembers_how_it_was_built(good_periods, period_semantics):
    periods = AnalysisPeriods(
        good_periods, period_semantics, description="Years with coverage"
    )
    periods._how_built = "some other way"
    copied = periods.copy()
    assert copied.how_built == "some other way"
    assert copied.description == "Years with coverage"
    # other objects are not affected
    again = AnalysisPeriods(good_periods, period_semantics)
    assert again.how_built == "given directly"


def test_printing(good_periods, period_semantics):
    # the periods last 364, 149, and 10 days
    printed = repr(AnalysisPeriods(good_periods, period_semantics))
    for words in [
        "AnalysisPeriods(",
        "'medicaid_2022'",
        "how_built          : given directly",
        "'patient_id'",
        "total_entities     : 3",
        "period_length_mean : 174.3 days",
        "period_length_min  : 10 days",
        "period_length_max  : 364 days",
        "earliest_start     : 2022-01-01",
        "latest_end         : 2022-12-31",
    ]:
        assert words in printed
    assert "description" not in printed


def test_printing_with_a_description(good_periods, period_semantics):
    periods = AnalysisPeriods(
        good_periods, period_semantics, description="Years with coverage"
    )
    assert "description        : Years with coverage\n" in repr(periods)
