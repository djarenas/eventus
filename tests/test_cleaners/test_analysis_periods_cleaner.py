"""
The cleaner of analysis periods: at the end, one period per entity.

There is one small table for each thing that can be done with an entity
that has several. Everything is typed by hand: each row is a made-up period,
what it should be in the clean data, and the reason in the report. The steps
that it shares with episodes have their own tests.
"""
from __future__ import annotations

import pandas as pd
import pytest

from eventus import (
    AnalysisPeriods,
    AnalysisPeriodsCleaner,
    AnalysisPeriodsCleanerConfig,
    AnalysisPeriodSemantics,
    EpisodesCleanerConfig
)
from eventus.cleaners.configs import IntervalsMergeConfig
from eventus.cleaners.intervals_cleaner import IntervalsCleaner
from eventus.reports import AnalysisPeriodsCleaningReport

# the period is not in the clean data
REJECTED = "rejected"


# ── The tables ────────────────────────────────────────────────────────────


@pytest.fixture
def reject_table():
    """With several_periods: reject, the default"""
    why = "more_than_one_period"
    return [
        # person, start, end             clean period                reason
        [1, "2022-01-01", "2022-03-31",  REJECTED,                   why],
        [1, "2022-06-01", "2022-12-31",  REJECTED,                   why],
        # only one
        [2, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        [3, "2022-08-01", "2022-08-31",  REJECTED,                   why],
        [3, "2022-03-01", "2022-03-31",  REJECTED,                   why],
        [3, "2022-05-01", "2022-05-10",  REJECTED,                   why],
        [4, "2022-01-01", "2022-12-31",  REJECTED,                   why],
        [4, "2022-03-01", "2022-03-31",  REJECTED,                   why],
    ]


@pytest.fixture
def first_table():
    """With several_periods: first"""
    why = "not_the_first_period"
    return [
        # person, start, end             clean period                reason
        [1, "2022-01-01", "2022-03-31",  "2022-01-01 to 2022-03-31", None],
        [1, "2022-06-01", "2022-12-31",  REJECTED,                   why],
        [2, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        # the first is by date, not by row
        [3, "2022-08-01", "2022-08-31",  REJECTED,                   why],
        [3, "2022-03-01", "2022-03-31",  "2022-03-01 to 2022-03-31", None],
        [3, "2022-05-01", "2022-05-10",  REJECTED,                   why],
        [4, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        [4, "2022-03-01", "2022-03-31",  REJECTED,                   why],
    ]


@pytest.fixture
def last_table():
    """With several_periods: last"""
    why = "not_the_last_period"
    return [
        # person, start, end             clean period                reason
        [1, "2022-01-01", "2022-03-31",  REJECTED,                   why],
        [1, "2022-06-01", "2022-12-31",  "2022-06-01 to 2022-12-31", None],
        [2, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        [3, "2022-08-01", "2022-08-31",  "2022-08-01 to 2022-08-31", None],
        [3, "2022-03-01", "2022-03-31",  REJECTED,                   why],
        [3, "2022-05-01", "2022-05-10",  REJECTED,                   why],
        # the last to start, even if it ends before the other one
        [4, "2022-01-01", "2022-12-31",  REJECTED,                   why],
        [4, "2022-03-01", "2022-03-31",  "2022-03-01 to 2022-03-31", None],
    ]


@pytest.fixture
def longest_table():
    """With several_periods: longest"""
    why = "not_the_longest_period"
    return [
        # person, start, end             clean period                reason
        [1, "2022-01-01", "2022-03-31",  REJECTED,                   why],
        [1, "2022-06-01", "2022-12-31",  "2022-06-01 to 2022-12-31", None],
        [2, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        # March is as long as August, and it is before
        [3, "2022-08-01", "2022-08-31",  REJECTED,                   why],
        [3, "2022-03-01", "2022-03-31",  "2022-03-01 to 2022-03-31", None],
        [3, "2022-05-01", "2022-05-10",  REJECTED,                   why],
        [4, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        [4, "2022-03-01", "2022-03-31",  REJECTED,                   why],
    ]


@pytest.fixture
def first_to_last_table():
    """With several_periods: first_to_last"""
    why = "first_start_to_last_end"
    return [
        # person, start, end             clean period                reason
        [1, "2022-01-01", "2022-03-31",  "2022-01-01 to 2022-12-31", None],
        [1, "2022-06-01", "2022-12-31",  "into row 0",               why],
        [2, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        [3, "2022-08-01", "2022-08-31",  "into row 4",               why],
        [3, "2022-03-01", "2022-03-31",  "2022-03-01 to 2022-08-31", None],
        [3, "2022-05-01", "2022-05-10",  "into row 4",               why],
        # the last end is in the first row
        [4, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31", None],
        [4, "2022-03-01", "2022-03-31",  "into row 6",               why],
    ]


# ── How they are checked ──────────────────────────────────────────────────


@pytest.fixture
def semantics():
    return AnalysisPeriodSemantics(
        identity="coverage",
        entity_id_col="person",
        start_time_col="start",
        end_time_col="end",
    )


def _build_raw(rows) -> pd.DataFrame:
    """The raw data, from rows that start with a person and two dates."""
    return pd.DataFrame(
        [row[:3] for row in rows], columns=["person", "start", "end"]
    )


def _as_text(periods) -> dict:
    """{person: 'start to end'}"""
    return {
        person: f"{start.date()} to {end.date()}"
        for person, start, end in periods.data[
            ["person", "start", "end"]
        ].itertuples(index=False)
    }


def _check_periods(table, semantics, several_periods):
    cleaner = AnalysisPeriodsCleaner(
        _build_raw(table),
        semantics,
        AnalysisPeriodsCleanerConfig(several_periods=several_periods),
    )
    periods = _as_text(cleaner.clean())
    log     = cleaner.get_log().set_index("original_row")
    assert log.index.is_unique
    for row, (person, _, _, clean, reason) in enumerate(table):
        if reason is None:
            assert row not in log.index
            assert periods.pop(person) == clean
            continue
        assert log.loc[row, "step"] == "one_period_per_entity"
        assert log.loc[row, "reason"] == reason
        got = (
            REJECTED if log.loc[row, "action"] == "rejected"
            else f"into row {log.loc[row, 'merged_into']}"
        )
        assert got == clean
    # there are no others
    assert periods == {}


def test_reject(reject_table, semantics):
    _check_periods(reject_table, semantics, "reject")


def test_first(first_table, semantics):
    _check_periods(first_table, semantics, "first")


def test_last(last_table, semantics):
    _check_periods(last_table, semantics, "last")


def test_longest(longest_table, semantics):
    _check_periods(longest_table, semantics, "longest")


def test_first_to_last(first_to_last_table, semantics):
    _check_periods(first_to_last_table, semantics, "first_to_last")


# ── It is the last step ───────────────────────────────────────────────────


def test_the_steps(reject_table, semantics):
    cleaner = AnalysisPeriodsCleaner(_build_raw(reject_table), semantics)
    cleaner.clean()
    assert [step.name for step in cleaner.get_report().steps] == [
        "missing_names",
        "missing_entity_ids",
        "unreadable_dates",
        "finer_than_resolution",
        "coarser_than_resolution",
        "missing_dates",
        "causality",
        "outside_date_limits",
        "columns_not_in_semantics",
        "duplicates",
        "one_period_per_entity",
    ]


def test_only_what_is_left_after_the_other_steps_counts(semantics):
    raw = _build_raw([
        # a repeated row
        [1, "2022-01-01", "2022-03-31"],
        [1, "2022-01-01", "2022-03-31"],
        # the second has no end
        [2, "2022-01-01", "2022-03-31"],
        [2, "2022-06-01", None],
        # one day apart
        [3, "2022-01-01", "2022-03-31"],
        [3, "2022-04-01", "2022-12-31"],
    ])
    config = AnalysisPeriodsCleanerConfig(
        merge_config=IntervalsMergeConfig(meaningful_gap_days=1)
    )
    cleaner = AnalysisPeriodsCleaner(raw, semantics, config)
    assert _as_text(cleaner.clean()) == {
        1: "2022-01-01 to 2022-03-31",
        2: "2022-01-01 to 2022-03-31",
        3: "2022-01-01 to 2022-12-31",
    }
    last = cleaner.get_report().steps[-1]
    assert last.name == "one_period_per_entity"
    assert last.n_rows_affected == 0


def test_the_original_rows_of_periods_merged_twice(semantics):
    raw = _build_raw([
        [1, "2022-06-01", "2022-06-30"],
        # these two are close, so they are merged first
        [1, "2022-01-01", "2022-01-10"],
        [1, "2022-01-05", "2022-02-01"],
        [2, "2022-01-01", "2022-12-31"],
    ])
    config = AnalysisPeriodsCleanerConfig(
        several_periods="first_to_last",
        merge_config=IntervalsMergeConfig(
            meaningful_gap_days=1, keep_original_rows=True
        ),
    )
    periods = AnalysisPeriodsCleaner(raw, semantics, config).clean()
    assert _as_text(periods) == {
        1: "2022-01-01 to 2022-06-30",
        2: "2022-01-01 to 2022-12-31",
    }
    assert periods.data["original_rows"].tolist() == ["1 | 2 | 0", "3"]


# ── What comes out ────────────────────────────────────────────────────────


def test_the_clean_periods(longest_table, semantics):
    raw     = _build_raw(longest_table)
    before  = raw.copy()
    config  = AnalysisPeriodsCleanerConfig(several_periods="longest")
    cleaner = AnalysisPeriodsCleaner(raw, semantics, config)
    periods = cleaner.clean()
    assert isinstance(periods, AnalysisPeriods)
    assert periods.how_built == "cleaned from raw data"
    # they pass every check of their class
    AnalysisPeriods(periods.data, semantics)
    # the raw data is as it was
    pd.testing.assert_frame_equal(raw, before)
    pd.testing.assert_frame_equal(cleaner.data, before)


def test_the_report(longest_table, semantics):
    config  = AnalysisPeriodsCleanerConfig(several_periods="longest")
    cleaner = AnalysisPeriodsCleaner(
        _build_raw(longest_table), semantics, config
    )
    cleaner.clean()
    report = cleaner.get_report()
    assert isinstance(report, AnalysisPeriodsCleaningReport)
    assert (
        "one_period_per_entity\n"
        "  rule: several_periods = longest\n"
        "  rejected: 4 rows (50.0% of raw data)\n"
        "    not_the_longest_period: 4\n"
        "  left: 4 rows, 4 unique person"
    ) in report._format_report()


@pytest.mark.filterwarnings("ignore:.*no rows are left")
def test_an_error_if_no_periods_are_left(semantics, capsys):
    raw = _build_raw([
        [1, "2022-01-01", "2022-03-31"],
        [1, "2022-06-01", "2022-12-31"],
    ])
    cleaner = AnalysisPeriodsCleaner(raw, semantics)
    with pytest.raises(ValueError, match="no periods are left") as error:
        cleaner.clean()
    assert str(error.value).startswith("[AnalysisPeriodsCleaner] Error: ")
    # the report is there to see why
    cleaner.print_report()
    assert "more_than_one_period: 2" in capsys.readouterr().out
    assert len(cleaner.get_rejected_rows()) == 2


# ── What the cleaner needs ────────────────────────────────────────────────


@pytest.mark.parametrize(
    "rules",
    [
        {"several_periods": "first_to_last"},
        {"merge_config": IntervalsMergeConfig(meaningful_gap_days=1)},
    ],
)
def test_every_column_that_is_kept_needs_a_rule_to_merge(semantics, rules):
    raw    = _build_raw([[1, "2022-01-01", "2022-03-31"]])
    config = AnalysisPeriodsCleanerConfig(
        drop_columns_not_in_semantics=False, **rules
    )
    # there are no other columns, so there is no problem
    AnalysisPeriodsCleaner(raw, semantics, config).clean()
    with pytest.raises(ValueError, match="does not mention: plan") as error:
        AnalysisPeriodsCleaner(raw.assign(plan="A"), semantics, config)
    assert str(error.value).startswith("[AnalysisPeriodsCleaner] Error: ")


def test_other_columns_can_be_kept_if_nothing_is_merged(semantics):
    raw = _build_raw([
        [1, "2022-01-01", "2022-03-31"],
        [1, "2022-06-01", "2022-12-31"],
    ]).assign(plan=["A", "B"])
    config = AnalysisPeriodsCleanerConfig(
        drop_columns_not_in_semantics=False, several_periods="last"
    )
    periods = AnalysisPeriodsCleaner(raw, semantics, config).clean()
    assert periods.data["plan"].tolist() == ["B"]


def test_errors_name_every_class(semantics):
    raw = _build_raw([[1, "2022-01-01", "2022-03-31"]])
    with pytest.raises(TypeError) as error:
        AnalysisPeriodsCleaner(raw, semantics, EpisodesCleanerConfig())
    assert str(error.value) == (
        "[AnalysisPeriodsCleaner] Error: [IntervalsCleaner] Error: "
        "[Cleaner] Error: config must be of type "
        "AnalysisPeriodsCleanerConfig, got EpisodesCleanerConfig"
    )


def test_the_class(semantics):
    assert issubclass(AnalysisPeriodsCleaner, IntervalsCleaner)
    raw     = _build_raw([[1, "2022-01-01", "2022-03-31"]])
    cleaner = AnalysisPeriodsCleaner(raw, semantics)
    assert cleaner.config == AnalysisPeriodsCleanerConfig()
    assert repr(cleaner) == (
        "AnalysisPeriodsCleaner(\n"
        "  rows    : 1\n"
        "  config  : AnalysisPeriodsCleanerConfig\n"
        "  has_run : False\n"
        ")"
    )
