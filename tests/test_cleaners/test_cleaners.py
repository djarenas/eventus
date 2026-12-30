"""
The cleaners: what happens to each row, the report, and the log.

The raw stays and visits are made up, in conftest.py, with a comment for
what should happen to each row. Every expected answer is typed by hand.
"""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pytest

from eventus import (
    DescriptorColConfig,
    EpisodeSemantics,
    Episodes,
    EpisodesCleaner,
    EpisodesCleanerConfig,
    Events,
    EventsCleaner,
    EventsCleanerConfig,
    EventSemantics
)
from eventus.cleaners.cleaner_base import Cleaner
from eventus.cleaners.configs import EventsMergeConfig, IntervalsMergeConfig
from eventus.cleaners.intervals_cleaner import IntervalsCleaner
from eventus.reports import EpisodesCleaningReport, EventsCleaningReport

# semantics warn that not every class uses the hours yet
uses_hours = pytest.mark.filterwarnings("ignore:.*time_resolution")


@pytest.fixture
def good(
    stays_to_clean,
    stays_to_clean_semantics,
    visits_to_clean,
    visits_to_clean_semantics,
):
    """The raw data and the semantics of each cleaner."""
    return {
        EpisodesCleaner: (stays_to_clean, stays_to_clean_semantics),
        EventsCleaner: (visits_to_clean, visits_to_clean_semantics),
    }


both_cleaners = pytest.mark.parametrize(
    "cls", [EpisodesCleaner, EventsCleaner]
)


def _why(rows) -> dict:
    """{original_row: (step, reason)}"""
    return {
        row: (step, reason)
        for row, step, reason in rows[
            ["cleaning_step", "cleaning_reason"]
        ].itertuples(name=None)
    }


def _rows_left(cleaner) -> dict:
    """{step: rows left after it}, in order."""
    return {s.name: s.n_rows_out for s in cleaner.get_report().steps}


def _as_text(data, date_cols) -> list[list]:
    """The rows as lists, with the dates as text."""
    data = data.copy()
    for col in date_cols:
        data[col] = data[col].dt.strftime("%Y-%m-%d")
    return data.values.tolist()


# ── Stays ─────────────────────────────────────────────────────────────────


def test_stays_with_the_default_config(
    stays_to_clean, stays_to_clean_semantics
):
    cleaner = EpisodesCleaner(stays_to_clean, stays_to_clean_semantics)
    stays   = cleaner.clean()
    assert isinstance(stays, Episodes)
    assert _as_text(stays.data, ["admit", "discharge"]) == [
        [1, "2022-01-01", "2022-01-05", "flu"],
        [1, "2022-01-06", "2022-01-08", "copd"],
        [3, "2022-05-01", "2022-05-02", "flu"],
    ]
    assert _why(cleaner.get_rejected_rows()) == {
        1: ("duplicates", "duplicate_row"),
        3: ("missing_entity_ids", "null_entity_id"),
        4: ("unreadable_dates", "unreadable_start_date"),
        5: ("missing_dates", "null_start_date | null_end_date"),
        6: ("missing_dates", "null_end_date"),
        7: ("causality", "end_before_start_rejected"),
        8: ("outside_date_limits", "before_date_floor"),
        9: ("outside_date_limits", "after_date_ceiling"),
    }
    assert _why(cleaner.get_changed_rows()) == {
        # its discharge is empty text
        5: ("missing_names", "missing_in_discharge"),
        10: ("finer_than_resolution", "rounded_down"),
    }


def test_the_steps_for_stays(stays_to_clean, stays_to_clean_semantics):
    cleaner = EpisodesCleaner(stays_to_clean, stays_to_clean_semantics)
    cleaner.clean()
    left = _rows_left(cleaner)
    assert list(left.items()) == [
        ("missing_names", 11),
        ("missing_entity_ids", 10),
        ("unreadable_dates", 9),
        ("finer_than_resolution", 9),
        ("coarser_than_resolution", 9),
        ("missing_dates", 7),
        ("causality", 6),
        ("outside_date_limits", 4),
        ("columns_not_in_semantics", 4),
        ("duplicates", 3),
    ]


def test_stays_with_every_repair(stays_to_clean, stays_to_clean_semantics):
    config = EpisodesCleanerConfig(
        coalesce_dates=True,
        causality_errors="swap",
        merge_config=IntervalsMergeConfig(
            meaningful_gap_days=1,
            descriptor_cols={"dx": "unique"},
            keep_original_rows=True,
        ),
    )
    cleaner = EpisodesCleaner(
        stays_to_clean, stays_to_clean_semantics, config
    )
    stays = cleaner.clean()
    assert _as_text(stays.data, ["admit", "discharge"]) == [
        [1, "2022-01-01", "2022-01-08", "copd | flu", "0 | 2"],
        [2, "2022-02-01", "2022-02-01", "flu", "6"],
        [2, "2022-03-01", "2022-03-09", "flu", "7"],
        [3, "2022-05-01", "2022-05-02", "flu", "10"],
    ]
    assert _why(cleaner.get_changed_rows()) == {
        5: ("missing_names", "missing_in_discharge"),
        6: ("one_date_missing", "end_coalesced_from_start"),
        7: ("causality", "end_before_start_swapped"),
        10: ("finer_than_resolution", "rounded_down"),
    }
    assert sorted(cleaner.get_rejected_rows().index) == [1, 3, 4, 5, 8, 9]
    assert list(_rows_left(cleaner).items()) == [
        ("missing_names", 11),
        ("missing_entity_ids", 10),
        ("unreadable_dates", 9),
        ("finer_than_resolution", 9),
        ("coarser_than_resolution", 9),
        ("one_date_missing", 9),
        ("missing_dates", 8),
        ("causality", 8),
        ("outside_date_limits", 6),
        ("columns_not_in_semantics", 6),
        ("duplicates", 5),
        ("close_in_time", 4),
    ]
    # the report has the rule, and the log says where a merged stay went
    assert cleaner.get_report().steps[-1].settings == {
        "meaningful_gap_days": 1
    }
    log = cleaner.get_log()
    assert log[log["action"] == "merged"].values.tolist() == [
        [2, "close_in_time", "merged", "adjacent", 0]
    ]


def test_a_missing_start_is_filled_from_the_end(stays_to_clean_semantics):
    raw = pd.DataFrame(
        {
            "person": [1], "admit": [None], "discharge": ["2022-01-05"],
            "dx": ["flu"],
        }
    )
    cleaner = EpisodesCleaner(
        raw,
        stays_to_clean_semantics,
        EpisodesCleanerConfig(coalesce_dates=True),
    )
    assert _as_text(cleaner.clean().data, ["admit", "discharge"]) == [
        [1, "2022-01-05", "2022-01-05", "flu"]
    ]
    assert _why(cleaner.get_changed_rows()) == {
        0: ("one_date_missing", "start_coalesced_from_end")
    }


def test_swap_keeps_both_dates_when_every_stay_is_backwards(
    stays_to_clean_semantics,
):
    """The later date was lost if no other stay was the right way."""
    raw = pd.DataFrame(
        {
            "person": [1, 2],
            "admit": ["2022-01-09", "2022-02-09"],
            "discharge": ["2022-01-01", "2022-02-01"],
            "dx": ["flu", "flu"],
        }
    )
    cleaner = EpisodesCleaner(
        raw,
        stays_to_clean_semantics,
        EpisodesCleanerConfig(causality_errors="swap"),
    )
    assert _as_text(cleaner.clean().data, ["admit", "discharge"]) == [
        [1, "2022-01-01", "2022-01-09", "flu"],
        [2, "2022-02-01", "2022-02-09", "flu"],
    ]


# ── Visits ────────────────────────────────────────────────────────────────


def test_visits_with_the_default_config(
    visits_to_clean, visits_to_clean_semantics
):
    cleaner = EventsCleaner(visits_to_clean, visits_to_clean_semantics)
    visits  = cleaner.clean()
    assert isinstance(visits, Events)
    assert _as_text(visits.data, ["visit_date"]) == [
        [1, "2022-01-05", "urgent"],
        [1, "2022-01-05", "minor"],
        [2, "2022-01-07", "minor"],
    ]
    assert _why(cleaner.get_rejected_rows()) == {
        1: ("duplicates", "duplicate_row"),
        3: ("missing_entity_ids", "null_entity_id"),
        4: ("unreadable_dates", "unreadable_date"),
        5: ("missing_dates", "null_date"),
        6: ("outside_date_limits", "before_date_floor"),
        7: ("outside_date_limits", "after_date_ceiling"),
    }
    assert _why(cleaner.get_changed_rows()) == {
        8: ("finer_than_resolution", "rounded_down")
    }


def test_the_report_says_what_is_incomplete(
    stays_to_merge,
    stays_to_merge_semantics,
    visits_to_merge,
    visits_to_merge_semantics,
):
    # stays 0, 2, 3, and 4 are merged, and so are visits 0, 1, and 7
    stays_to_merge["bmi"]   = stays_to_merge["bmi"].astype(float)
    visits_to_merge["wait"] = visits_to_merge["wait"].astype(float)
    stays_to_merge.loc[3, "bmi"]   = None
    visits_to_merge.loc[1, "wait"] = None
    stays = EpisodesCleaner(
        stays_to_merge,
        stays_to_merge_semantics,
        EpisodesCleanerConfig(
            merge_config=IntervalsMergeConfig(
                meaningful_gap_days=1, descriptor_cols={"bmi": "max"}
            )
        ),
    )
    assert stays.clean().data["bmi"].iloc[0] == 26
    step = stays.get_report().steps[-1]
    assert step.incomplete_by_column == {"bmi": 1}

    visits = EventsCleaner(
        visits_to_merge,
        visits_to_merge_semantics,
        EventsCleanerConfig(
            merge_config=EventsMergeConfig(
                descriptor_cols={"wait": "mean"}
            )
        ),
    )
    # 30 and 40
    assert visits.clean().data["wait"].iloc[0] == 35
    step = visits.get_report().steps[-1]
    assert step.incomplete_by_column == {"wait": 1}


def test_visits_that_are_consolidated(
    visits_to_clean, visits_to_clean_semantics
):
    config = EventsCleanerConfig(
        merge_config=EventsMergeConfig(
            descriptor_cols={"triage": "unique"}, keep_original_rows=True
        )
    )
    cleaner = EventsCleaner(
        visits_to_clean, visits_to_clean_semantics, config
    )
    assert _as_text(cleaner.clean().data, ["visit_date"]) == [
        [1, "2022-01-05", "minor | urgent", "0 | 2"],
        [2, "2022-01-07", "minor", "8"],
    ]
    assert list(_rows_left(cleaner).items()) == [
        ("missing_names", 9),
        ("missing_entity_ids", 8),
        ("unreadable_dates", 7),
        ("finer_than_resolution", 7),
        ("coarser_than_resolution", 7),
        ("missing_dates", 6),
        ("outside_date_limits", 4),
        ("columns_not_in_semantics", 4),
        ("duplicates", 3),
        ("same_date", 2),
    ]


# ── Missing names ─────────────────────────────────────────────────────────


def test_missing_names(stays_to_clean_semantics):
    raw = pd.DataFrame(
        {
            "person": [1, 2, -99, 3],
            "admit": ["2022-01-01", "unknown", "2022-01-01", "2022-01-01"],
            "discharge": ["2022-01-02"] * 4,
            "dx": ["flu", "N/A", "flu", " N/A "],
            # the semantics does not name this one
            "note": ["N/A"] * 4,
        }
    )
    names   = ["N/A", "unknown", -99]
    cleaner = EpisodesCleaner(
        raw,
        stays_to_clean_semantics,
        EpisodesCleanerConfig(
            missing_names=names, drop_columns_not_in_semantics=False
        ),
    )
    clean = cleaner.clean().data
    assert clean["person"].tolist() == [1, 3]
    assert clean["dx"].isna().tolist() == [False, True]
    assert clean["note"].tolist() == ["N/A", "N/A"]
    assert _why(cleaner.get_changed_rows()) == {
        1: ("missing_names", "missing_in_admit | missing_in_dx"),
        3: ("missing_names", "missing_in_dx"),
    }
    # a missing person is for the next step
    assert _why(cleaner.get_rejected_rows()) == {
        1: ("missing_dates", "null_start_date"),
        2: ("missing_entity_ids", "null_entity_id"),
    }
    step = cleaner.get_report().steps[0]
    assert (step.name, step.settings) == (
        "missing_names", {"missing_names": names}
    )


def test_a_name_is_only_missing_if_the_config_says_so(
    stays_to_clean_semantics,
):
    raw = pd.DataFrame(
        {
            "person": [1], "admit": ["2022-01-01"],
            "discharge": ["2022-01-02"], "dx": ["N/A"],
        }
    )
    cleaner = EpisodesCleaner(raw, stays_to_clean_semantics)
    assert cleaner.clean().data["dx"].tolist() == ["N/A"]
    assert cleaner.get_report().steps[0].settings == {}


# ── Reading numbers ───────────────────────────────────────────────────────


@pytest.fixture
def heavy_stays():
    """Four raw stays with a BMI, and what it is in the clean data."""
    return pd.DataFrame(
        {
            "person": [1, 2, 3, 4],
            "admit": ["2022-01-01"] * 4,
            "discharge": ["2022-01-02"] * 4,
            #       20.5    blank    blank  blank, but it was never given
            "bmi": ["20.5", "heavy", "1,200", "N/A"],
            # not numeric, so any text is fine
            "dx": ["5", "heavy", "flu", "flu"],
        }
    )


def test_numeric_columns_have_only_numbers(
    heavy_stays, stays_to_clean_semantics
):
    semantics = replace(
        stays_to_clean_semantics,
        descriptor_cols={
            "dx": DescriptorColConfig(type="category"),
            "bmi": DescriptorColConfig(type="numeric"),
        },
    )
    cleaner = EpisodesCleaner(
        heavy_stays,
        semantics,
        EpisodesCleanerConfig(missing_names=["N/A"]),
    )
    clean = cleaner.clean().data
    # every stay is kept
    assert clean["person"].tolist() == [1, 2, 3, 4]
    assert clean["bmi"].dtype == float
    assert clean["bmi"].dropna().to_dict() == {0: 20.5}
    assert clean["dx"].tolist() == ["5", "heavy", "flu", "flu"]
    # with the text as it was
    changed = cleaner.get_changed_rows()
    assert _why(changed) == {
        1: ("unreadable_numbers", "unreadable_bmi"),
        2: ("unreadable_numbers", "unreadable_bmi"),
        3: ("missing_names", "missing_in_bmi"),
    }
    assert changed["bmi"].to_dict() == {1: "heavy", 2: "1,200", 3: "N/A"}


def test_no_step_for_numbers_without_numeric_columns(good):
    cleaner = EventsCleaner(*good[EventsCleaner])
    cleaner.clean()
    assert "unreadable_numbers" not in _rows_left(cleaner)


def test_events_have_a_step_for_numbers(
    visits_to_merge, visits_to_merge_semantics
):
    visits  = visits_to_merge.assign(wait=["30"] * 7 + ["long"])
    cleaner = EventsCleaner(visits, visits_to_merge_semantics)
    cleaner.clean()
    assert _why(cleaner.get_changed_rows()) == {
        7: ("unreadable_numbers", "unreadable_wait")
    }


# ── Reading dates ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "date_format, value, example",
    [
        ("%m/%d/%Y", "01/31/2022", "01/02/2022 is January 2, 2022"),
        ("%d.%m.%y", "31.01.22", "02.01.22 is January 2, 2022"),
        ("%Y%m%d", 20220131, "20220102 is January 2, 2022"),
    ],
)
def test_input_date_format(
    visits_to_clean_semantics, date_format, value, example, capsys
):
    raw = pd.DataFrame(
        {"person": [1], "visit_date": [value], "triage": ["minor"]}
    )
    cleaner = EventsCleaner(
        raw,
        visits_to_clean_semantics,
        EventsCleanerConfig(input_date_format=date_format),
    )
    assert _as_text(cleaner.clean().data, ["visit_date"]) == [
        [1, "2022-01-31", "minor"]
    ]
    steps = {s.name: s for s in cleaner.get_report().steps}
    assert steps["unreadable_dates"].settings == {
        "input_date_format": date_format,
        "date_example": example,
    }
    cleaner.print_report()
    assert f"  rule: date_example = {example}\n" in capsys.readouterr().out


def test_numbers_need_a_date_format(visits_to_clean_semantics):
    raw = pd.DataFrame(
        {"person": [1], "visit_date": [20220131], "triage": ["minor"]}
    )
    cleaner = EventsCleaner(raw, visits_to_clean_semantics)
    with pytest.raises(TypeError) as error:
        cleaner.clean()
    assert str(error.value) == (
        "[EventsCleaner] Error: 'visit_date' must have dates, got int "
        "20220131. Say how they are written with input_date_format in the "
        "config, e.g. '%Y%m%d'."
    )
    # it did not finish, so there are no results
    assert not cleaner.has_run


@uses_hours
def test_dates_finer_and_coarser_than_the_hour():
    semantics = EventSemantics(
        entity_id_col="person", date_col="when", time_resolution="hour"
    )
    raw = pd.DataFrame(
        {
            "person": [1, 2, 3],
            "when": ["2022-01-31 10:45", "2022-01-31 10:00", "2022-01-31"],
        }
    )
    cleaner = EventsCleaner(raw, semantics)
    assert cleaner.clean().data["when"].tolist() == [
        pd.Timestamp("2022-01-31 10:00"),
        pd.Timestamp("2022-01-31 10:00"),
        pd.Timestamp("2022-01-31 00:00"),
    ]
    assert _why(cleaner.get_changed_rows()) == {
        0: ("finer_than_resolution", "rounded_down"),
        2: ("coarser_than_resolution", "no_time_so_midnight"),
    }


# ── Date limits ───────────────────────────────────────────────────────────


@uses_hours
@pytest.mark.parametrize(
    "resolution, floor, ceiling, used, kept",
    [
        # both limits are included
        ("day", "2020-12-30", "2020-12-31",
         ("2020-12-30", "2020-12-31"), [1, 2, 3, 4]),
        # a limit with a time is rounded down like the data
        ("day", "2020-12-30 12:00", "2020-12-31 12:00",
         ("2020-12-30", "2020-12-31"), [1, 2, 3, 4]),
        # without a time, the ceiling is the whole day
        ("hour", "2020-12-30", "2020-12-31",
         ("2020-12-30 00:00", "2020-12-31 23:00"), [1, 2, 3, 4]),
        ("minute", "2020-12-30", "2020-12-31",
         ("2020-12-30 00:00", "2020-12-31 23:59"), [1, 2, 3, 4]),
        ("second", "2020-12-30", "2020-12-31",
         ("2020-12-30 00:00:00", "2020-12-31 23:59:59"), [1, 2, 3, 4]),
        # with a time, it is that time
        ("hour", "2020-12-31 08:00", "2020-12-31 09:00",
         ("2020-12-31 08:00", "2020-12-31 09:00"), [3]),
        # and up to the last second of a minute
        ("second", "2020-12-31", "2020-12-31 09:30",
         ("2020-12-31 00:00:00", "2020-12-31 09:30:59"), [2, 3]),
    ],
)
def test_date_limits(resolution, floor, ceiling, used, kept):
    semantics = EventSemantics(
        entity_id_col="person", date_col="when", time_resolution=resolution
    )
    raw = pd.DataFrame(
        {
            "person": [0, 1, 2, 3, 4, 5],
            "when": [
                "2020-12-29 23:59:59",
                "2020-12-30 00:00:00",
                "2020-12-31 00:00:00",
                "2020-12-31 09:30:45",
                "2020-12-31 23:59:59",
                "2021-01-01 00:00:00",
            ],
        }
    )
    config  = EventsCleanerConfig(date_floor=floor, date_ceiling=ceiling)
    cleaner = EventsCleaner(raw, semantics, config)
    assert cleaner.clean().data["person"].tolist() == kept
    step = {s.name: s for s in cleaner.get_report().steps}[
        "outside_date_limits"
    ]
    assert step.settings == dict(
        zip(("date_floor", "date_ceiling"), used)
    )


# ── Columns that the semantics does not mention ───────────────────────────


MERGING = {
    EpisodesCleaner: {
        "merge_config": IntervalsMergeConfig(meaningful_gap_days=1)
    },
    EventsCleaner: {"merge_config": EventsMergeConfig()},
}


@both_cleaners
@pytest.mark.parametrize("merge", [False, True])
def test_columns_not_in_the_semantics_are_dropped(good, cls, merge):
    data, semantics = good[cls]
    named   = list(data.columns)
    data    = data.assign(insurer="a", notes="b")
    cleaner = cls(
        data, semantics, cls.CONFIG(**(MERGING[cls] if merge else {}))
    )
    assert list(cleaner.clean().data.columns) == named
    # the report has their names
    step = next(
        s for s in cleaner.get_report().steps
        if s.name == "columns_not_in_semantics"
    )
    assert step.columns_dropped == ["insurer", "notes"]
    assert step.settings == {"drop_columns_not_in_semantics": True}
    # nothing happened to any row, and the raw rows still have them
    assert "columns_not_in_semantics" not in set(cleaner.get_log()["step"])
    assert set(cleaner.get_rejected_rows()["insurer"]) == {"a"}


@both_cleaners
def test_columns_not_in_the_semantics_can_be_kept(good, cls):
    data, semantics = good[cls]
    data    = data.assign(insurer="a")
    cleaner = cls(
        data, semantics, cls.CONFIG(drop_columns_not_in_semantics=False)
    )
    assert set(cleaner.clean().data["insurer"]) == {"a"}
    assert "columns_not_in_semantics" not in _rows_left(cleaner)


@both_cleaners
def test_every_column_that_is_kept_needs_a_rule_to_merge(good, cls):
    data, semantics = good[cls]
    config = cls.CONFIG(drop_columns_not_in_semantics=False, **MERGING[cls])
    # the semantics mentions every column, so there is no problem
    cls(data, semantics, config).clean()
    with pytest.raises(ValueError) as error:
        cls(data.assign(insurer="a", notes="b"), semantics, config)
    message = str(error.value)
    assert message.startswith(_error_start(cls))
    assert "does not mention: insurer, notes. " in message
    assert "Add them to descriptor_cols" in message


# ── Duplicates ────────────────────────────────────────────────────────────


def test_duplicates_can_be_kept(visits_to_clean, visits_to_clean_semantics):
    cleaner = EventsCleaner(
        visits_to_clean,
        visits_to_clean_semantics,
        EventsCleanerConfig(drop_duplicate_rows=False),
    )
    assert len(cleaner.clean()) == 4
    assert "duplicates" not in _rows_left(cleaner)


# ── Results ───────────────────────────────────────────────────────────────


@both_cleaners
@pytest.mark.parametrize(
    "method, what",
    [
        ("get_report", "report"),
        ("print_report", "report"),
        ("get_log", "log"),
        ("get_rejected_rows", "log"),
        ("get_changed_rows", "log"),
    ],
)
def test_there_are_no_results_before_clean(good, cls, method, what):
    cleaner = cls(*good[cls])
    assert (cleaner.has_run, cleaner.report, cleaner.log) == (
        False, None, None
    )
    with pytest.raises(ValueError) as error:
        getattr(cleaner, method)()
    assert str(error.value) == (
        f"[{cls.__name__}] Error: there is no {what} yet. Run .clean() first."
    )


@pytest.mark.parametrize(
    "cls, report",
    [
        (EpisodesCleaner, EpisodesCleaningReport),
        (EventsCleaner, EventsCleaningReport),
    ],
)
def test_the_report_and_the_log(good, cls, report, capsys):
    data, semantics = good[cls]
    cleaner = cls(data, semantics)
    clean   = cleaner.clean()
    assert cleaner.has_run
    assert type(cleaner.get_report()) is report
    assert cleaner.get_report() is cleaner.report
    assert cleaner.get_log() is cleaner.log
    assert cleaner.report.n_rows_in == len(data)
    assert cleaner.report.n_rows_out == len(clean)
    # the report counts what the tables list
    assert cleaner.report.n_rows_rejected == len(cleaner.get_rejected_rows())
    assert cleaner.report.n_rows_changed == len(cleaner.get_changed_rows())
    cleaner.print_report()
    assert f"cleaning report: {semantics.identity}" in capsys.readouterr().out


def test_rejected_and_changed_rows_are_as_in_the_raw_data(
    stays_to_clean, stays_to_clean_semantics
):
    # an index that repeats, to be sure the rows are found by position
    stays_to_clean.index = [5] * len(stays_to_clean)
    cleaner = EpisodesCleaner(stays_to_clean, stays_to_clean_semantics)
    cleaner.clean()
    rejected = cleaner.get_rejected_rows()
    assert rejected.index.name == "original_row"
    assert rejected.loc[4].tolist() == [
        2, "hello", "2022-01-05", "flu",
        "unreadable_dates", "unreadable_start_date",
    ]
    # as it was before it was rounded
    assert cleaner.get_changed_rows().loc[10, "admit"] == "2022-05-01 10:45"


@both_cleaners
def test_the_raw_data_is_never_changed(good, cls):
    data, semantics = good[cls]
    before  = data.copy(deep=True)
    cleaner = cls(data, semantics)
    first   = cleaner.clean()
    pd.testing.assert_frame_equal(data, before)
    # nor is the cleaner by what is done to the raw data afterwards
    data["person"] = 99
    pd.testing.assert_frame_equal(cleaner.data, before)
    # so it can be run again
    pd.testing.assert_frame_equal(cleaner.clean().data, first.data)
    assert cleaner.report.n_rows_out == len(first)


@pytest.mark.parametrize(
    "cls, data_object", [(EpisodesCleaner, Episodes), (EventsCleaner, Events)]
)
def test_clean_data_passes_every_check_of_its_class(good, cls, data_object):
    data, semantics = good[cls]
    clean = cls(data, semantics).clean()
    again = data_object(clean.data, semantics)
    pd.testing.assert_frame_equal(again.data, clean.data)


@both_cleaners
def test_a_warning_when_no_rows_are_left(good, cls):
    data, semantics = good[cls]
    cleaner = cls(data.iloc[[3]], semantics)
    with pytest.warns(UserWarning, match="no rows are left") as warned:
        clean = cleaner.clean()
    assert str(warned[0].message).startswith(f"[{cls.__name__}] Warning: ")
    # it points here, not inside eventus
    assert warned[0].filename == __file__
    assert len(clean) == 0
    assert cleaner.has_run


# ── What a cleaner needs ──────────────────────────────────────────────────


def _error_start(cls) -> str:
    between = (
        "[IntervalsCleaner] Error: " if issubclass(cls, IntervalsCleaner)
        else ""
    )
    return f"[{cls.__name__}] Error: {between}[Cleaner] Error: "


@both_cleaners
def test_the_default_config(good, cls):
    assert cls(*good[cls]).config == cls.CONFIG()


@both_cleaners
def test_errors_name_every_class(good, cls):
    data, semantics = good[cls]
    other = EventsCleaner if cls is EpisodesCleaner else EpisodesCleaner
    wrong = [
        # not a DataFrame, the other semantics, and the other config
        (TypeError, ([1, 2], semantics)),
        (TypeError, (data, good[other][1])),
        (TypeError, (data, semantics, other.CONFIG())),
    ]
    for error_type, arguments in wrong:
        with pytest.raises(error_type) as error:
            cls(*arguments)
        assert str(error.value).startswith(_error_start(cls))


@pytest.mark.parametrize(
    "cls, col",
    [
        (EpisodesCleaner, "person"),
        (EpisodesCleaner, "admit"),
        (EpisodesCleaner, "discharge"),
        (EpisodesCleaner, "dx"),
        (EventsCleaner, "person"),
        (EventsCleaner, "visit_date"),
        (EventsCleaner, "triage"),
    ],
)
def test_every_column_in_the_semantics_must_be_there(good, cls, col):
    data, semantics = good[cls]
    with pytest.raises(ValueError) as error:
        cls(data.drop(columns=col), semantics)
    assert str(error.value).startswith(_error_start(cls))
    assert col in str(error.value)


@pytest.mark.parametrize(
    "cls, name, config",
    [
        (
            EpisodesCleaner,
            "episode_id_col",
            EpisodesCleanerConfig(
                merge_config=IntervalsMergeConfig(meaningful_gap_days=1)
            ),
        ),
        (
            EpisodesCleaner,
            "episode_type_col",
            EpisodesCleanerConfig(
                merge_config=IntervalsMergeConfig(meaningful_gap_days=1)
            ),
        ),
        (
            EventsCleaner,
            "event_id_col",
            EventsCleanerConfig(merge_config=EventsMergeConfig()),
        ),
    ],
)
def test_ids_and_types_are_not_lost(good, cls, name, config):
    """In both, rows 0 and 2 are merged. Row 1 repeats row 0."""
    data, semantics = good[cls]
    semantics = replace(semantics, **{name: "label"})
    # the column must be there
    with pytest.raises(ValueError, match="label"):
        cls(data, semantics, config)
    labels = ["x", "x", "y"] + ["z"] * (len(data) - 3)
    clean  = cls(data.assign(label=labels), semantics, config).clean()
    assert clean.data["label"].tolist() == ["x | y", "z"]
    # and the clean data passes every check of its class
    type(clean)(clean.data, semantics)


@pytest.mark.parametrize(
    "cls, config, start",
    [
        (
            EpisodesCleaner,
            EpisodesCleanerConfig(
                merge_config=IntervalsMergeConfig(
                    meaningful_gap_days=1, descriptor_cols={"x": "unique"}
                )
            ),
            "[EpisodesCleaner] Error: [IntervalsCleaner] Error: "
            "[Cleaner] Error: [IntervalsMergeConfig] Error: ",
        ),
        (
            EventsCleaner,
            EventsCleanerConfig(
                merge_config=EventsMergeConfig(
                    descriptor_cols={"x": "unique"}
                )
            ),
            "[EventsCleaner] Error: [Cleaner] Error: "
            "[EventsMergeConfig] Error: ",
        ),
    ],
)
def test_the_rules_for_merging_fit_the_semantics(good, cls, config, start):
    with pytest.raises(ValueError) as error:
        cls(*good[cls], config)
    assert str(error.value).startswith(start)
    assert "['x']" in str(error.value)


# ── The parents ───────────────────────────────────────────────────────────


def test_the_family():
    assert issubclass(IntervalsCleaner, Cleaner)
    assert issubclass(EpisodesCleaner, IntervalsCleaner)
    assert issubclass(EventsCleaner, Cleaner)
    assert not issubclass(EventsCleaner, IntervalsCleaner)


@pytest.mark.parametrize("parent", [Cleaner, IntervalsCleaner])
def test_parents_cannot_be_created(good, parent):
    with pytest.raises(TypeError, match="abstract"):
        parent(*good[EpisodesCleaner])


@pytest.mark.parametrize(
    "method", ["get_date_columns", "list_steps", "__repr__"]
)
def test_what_a_child_must_write(good, method):
    cleaner = EventsCleaner(*good[EventsCleaner])
    with pytest.raises(NotImplementedError) as error:
        getattr(super(EventsCleaner, cleaner), method)()
    assert f"{method}() must be written by the child class" in (
        str(error.value)
    )


def test_repr(good):
    cleaner = EpisodesCleaner(*good[EpisodesCleaner])
    assert repr(cleaner) == (
        "EpisodesCleaner(\n"
        "  rows    : 11\n"
        "  config  : EpisodesCleanerConfig\n"
        "  has_run : False\n"
        ")"
    )
    cleaner.clean()
    assert "has_run : True" in repr(cleaner)
