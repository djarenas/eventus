"""
One small table for each thing that cleaning does.

Each row is one made-up stay: what it is in the raw data, what it should be
in the clean data, and the reason in the report. Everything is typed by
hand, so the tables can be read, and corrected, without reading any code.

Merging has its own tables, in conftest.py and test_merge_utils.py.
"""
from __future__ import annotations

import datetime

import pandas as pd
import pytest

from eventus import (
    DescriptorColConfig,
    EpisodeSemantics,
    EpisodesCleaner,
    EpisodesCleanerConfig
)

# in the clean data, it is a blank
MISSING = None
# the stay is not in the clean data
REJECTED = "rejected"

DATE_COLS = ["admit", "discharge"]


# ── The tables ────────────────────────────────────────────────────────────


@pytest.fixture
def missing_names_table():
    """With missing_names: ['N/A', -99]"""
    return [
        # raw dx     clean dx    reason
        ["flu",      "flu",      None],
        ["N/A",      MISSING,    "missing_in_dx"],
        [" N/A ",    MISSING,    "missing_in_dx"],
        ["-99",      MISSING,    "missing_in_dx"],
        [-99,        MISSING,    "missing_in_dx"],
        ["",         MISSING,    "missing_in_dx"],
        ["   ",      MISSING,    "missing_in_dx"],
        # it was a blank already, so nothing changed
        [None,       MISSING,    None],
        # not exactly the same as a name in the list
        ["n/a",      "n/a",      None],
        ["unknown",  "unknown",  None],
    ]


@pytest.fixture
def numbers_table():
    """With missing_names: ['N/A']"""
    return [
        # raw bmi   clean bmi   reason
        ["20.5",    20.5,       None],
        [" 7 ",     7,          None],
        [22,        22,         None],
        ["heavy",   MISSING,    "unreadable_bmi"],
        ["12 kg",   MISSING,    "unreadable_bmi"],
        ["1,200",   MISSING,    "unreadable_bmi"],
        ["N/A",     MISSING,    "missing_in_bmi"],
        ["",        MISSING,    "missing_in_bmi"],
        [None,      MISSING,    None],
    ]


@pytest.fixture
def dates_table():
    """With the default config, and time_resolution: day"""
    return [
        # raw admit               clean admit     reason
        ["2022-01-31",            "2022-01-31",   None],
        [datetime.date(2022, 1, 31), "2022-01-31", None],
        # more than we need
        ["2022-01-31 10:45",      "2022-01-31",   "rounded_down"],
        ["2022-01-31T10:45:30",   "2022-01-31",   "rounded_down"],
        # midnight, so nothing was lost
        ["2022-01-31 00:00",      "2022-01-31",   None],
        # another format, a day that does not exist, and not a date
        ["01/31/2022",            REJECTED,       "unreadable_start_date"],
        ["2022-02-30",            REJECTED,       "unreadable_start_date"],
        ["hello",                 REJECTED,       "unreadable_start_date"],
        # never given
        ["",                      REJECTED,       "null_start_date"],
        [None,                    REJECTED,       "null_start_date"],
    ]


@pytest.fixture
def hours_table():
    """With the default config, and time_resolution: hour"""
    return [
        # raw admit              clean admit           reason
        ["2022-01-31 10:00",     "2022-01-31 10:00",   None],
        ["2022-01-31 10:45",     "2022-01-31 10:00",   "rounded_down"],
        ["2022-01-31",           "2022-01-31 00:00",   "no_time_so_midnight"],
    ]


@pytest.fixture
def date_formats_table():
    """
    The same raw dates, with two values of input_date_format. The first row
    is why the wrong format is dangerous: there is no error.
    """
    return [
        # raw admit      %m/%d/%Y        %d/%m/%Y
        ["01/02/2022",   "2022-01-02",   "2022-02-01"],
        ["01/31/2022",   "2022-01-31",   REJECTED],
        ["31/01/2022",   REJECTED,       "2022-01-31"],
        # our own format is not the one in the config
        ["2022-01-31",   REJECTED,       REJECTED],
    ]


@pytest.fixture
def start_and_end_table():
    """With the default config"""
    return [
        # raw admit, discharge         clean stay   reason
        ["2022-01-01", "2022-01-05",   "the same",  None],
        # in and out on the same day
        ["2022-01-01", "2022-01-01",   "the same",  None],
        ["2022-01-05", "2022-01-01",   REJECTED,
         "end_before_start_rejected"],
        ["2022-01-01", None,           REJECTED,    "null_end_date"],
        [None,         "2022-01-05",   REJECTED,    "null_start_date"],
        [None,         None,           REJECTED,
         "null_start_date | null_end_date"],
        ["hello",      "2022-01-05",   REJECTED,    "unreadable_start_date"],
    ]


@pytest.fixture
def start_and_end_repaired_table():
    """With coalesce_dates: true, and causality_errors: swap"""
    return [
        # raw admit, discharge         clean admit, discharge       reason
        ["2022-01-01", "2022-01-05",   "2022-01-01 to 2022-01-05",  None],
        ["2022-01-05", "2022-01-01",   "2022-01-01 to 2022-01-05",
         "end_before_start_swapped"],
        ["2022-01-01", None,           "2022-01-01 to 2022-01-01",
         "end_coalesced_from_start"],
        [None,         "2022-01-05",   "2022-01-05 to 2022-01-05",
         "start_coalesced_from_end"],
        # there is nothing to repair these with
        [None,         None,           REJECTED,
         "null_start_date | null_end_date"],
        # something was written, and we do not know what
        ["hello",      "2022-01-05",   REJECTED,
         "unreadable_start_date"],
    ]


@pytest.fixture
def date_limits_table():
    """With date_floor: 2022-01-01, and date_ceiling: 2022-12-31"""
    return [
        # raw admit, discharge         clean stay   reason
        ["2022-03-01", "2022-03-05",   "the same",  None],
        # on the limits
        ["2022-01-01", "2022-12-31",   "the same",  None],
        # one day too early, and one day too late
        ["2021-12-31", "2022-01-05",   REJECTED,    "before_date_floor"],
        ["2022-12-30", "2023-01-01",   REJECTED,    "after_date_ceiling"],
        ["2021-12-31", "2023-01-01",   REJECTED,
         "before_date_floor | after_date_ceiling"],
    ]


@pytest.fixture
def duplicates_table():
    """With the default config"""
    return [
        # person, admit, discharge, dx                  clean stay   reason
        [1, "2022-01-01", "2022-01-05", "flu",          "the same",  None],
        [1, "2022-01-01", "2022-01-05", "flu",          REJECTED,
         "duplicate_row"],
        # one thing is different
        [2, "2022-01-01", "2022-01-05", "flu",          "the same",  None],
        [1, "2022-01-02", "2022-01-05", "flu",          "the same",  None],
        [1, "2022-01-01", "2022-01-06", "flu",          "the same",  None],
        [1, "2022-01-01", "2022-01-05", "asthma",       "the same",  None],
        # only the time was different, and it is not kept
        [1, "2022-01-01 08:00", "2022-01-05", "flu",    REJECTED,
         "duplicate_row"],
        # and once more, not next to the first one
        [1, "2022-01-01", "2022-01-05", "flu",          REJECTED,
         "duplicate_row"],
    ]


@pytest.fixture
def dropped_column_table():
    """With the default config. The semantics does not mention insurer"""
    return [
        # person, admit, discharge, insurer             clean stay   reason
        [1, "2022-01-01", "2022-01-05", "A",            "the same",  None],
        # only the insurer is different, and it is not kept
        [1, "2022-01-01", "2022-01-05", "B",            REJECTED,
         "duplicate_row"],
        # something else is different too
        [1, "2022-01-01", "2022-01-06", "B",            "the same",  None],
        [2, "2022-01-01", "2022-01-05", "A",            "the same",  None],
    ]


@pytest.fixture
def kept_column_table():
    """With drop_columns_not_in_semantics: false"""
    return [
        # person, admit, discharge, insurer             clean stay   reason
        [1, "2022-01-01", "2022-01-05", "A",            "the same",  None],
        # only the insurer is different, and it is kept
        [1, "2022-01-01", "2022-01-05", "B",            "the same",  None],
        # nothing is different
        [1, "2022-01-01", "2022-01-05", "B",            REJECTED,
         "duplicate_row"],
    ]


# ── How they are checked ──────────────────────────────────────────────────


def _clean(raw_cols, rows, time_resolution="day", **rules):
    """
    Clean the stays, and return what became of each one: its clean values
    and the reason, or REJECTED and the reason.

    rows has the raw values of raw_cols. The rest of each stay is good, and
    each stay is of another person if raw_cols does not say.
    """
    n    = len(rows)
    good = {
        "person": list(range(n)),
        "admit": ["2000-01-01"] * n,
        "discharge": ["2050-01-01"] * n,
        "dx": ["flu"] * n,
        "bmi": [25] * n,
    }
    for i, col in enumerate(raw_cols):
        good[col] = pd.Series([row[i] for row in rows], dtype=object)
    raw = pd.DataFrame(good)

    semantics = EpisodeSemantics(
        entity_id_col="person",
        start_time_col="admit",
        end_time_col="discharge",
        time_resolution=time_resolution,
        descriptor_cols={
            "dx": DescriptorColConfig(type="category"),
            "bmi": DescriptorColConfig(type="numeric"),
        },
    )
    cleaner = EpisodesCleaner(raw, semantics, EpisodesCleanerConfig(**rules))
    # the clean stays are in the same order as the raw ones
    clean    = iter(cleaner.clean().data.to_dict("records"))
    rejected = cleaner.get_rejected_rows()["cleaning_reason"].to_dict()
    changed  = cleaner.get_changed_rows()["cleaning_reason"].to_dict()
    return [
        (REJECTED, rejected[row]) if row in rejected
        else (next(clean), changed.get(row))
        for row in range(n)
    ]


def _value(stay, col, date_format="%Y-%m-%d"):
    """One value of a clean stay, as it is typed in the tables."""
    if stay == REJECTED:
        return REJECTED
    value = stay[col]
    if isinstance(value, pd.Timestamp):
        return value.strftime(date_format)
    return MISSING if pd.isna(value) else value


def _dates(stay) -> str:
    if stay == REJECTED:
        return REJECTED
    return f"{_value(stay, 'admit')} to {_value(stay, 'discharge')}"


def test_missing_names(missing_names_table):
    stays = _clean(["dx"], missing_names_table, missing_names=["N/A", -99])
    assert [
        [raw, _value(stay, "dx"), why]
        for (raw, *_), (stay, why) in zip(missing_names_table, stays)
    ] == missing_names_table


def test_numbers(numbers_table):
    stays = _clean(["bmi"], numbers_table, missing_names=["N/A"])
    assert [
        [raw, _value(stay, "bmi"), why]
        for (raw, *_), (stay, why) in zip(numbers_table, stays)
    ] == numbers_table


def test_dates(dates_table):
    stays = _clean(["admit"], dates_table)
    assert [
        [raw, _value(stay, "admit"), why]
        for (raw, *_), (stay, why) in zip(dates_table, stays)
    ] == dates_table


# the semantics warn that not every class uses the hours yet
@pytest.mark.filterwarnings("ignore:.*time_resolution")
def test_hours(hours_table):
    rows  = [[raw, "2050-01-01 00:00"] for raw, *_ in hours_table]
    stays = _clean(["admit", "discharge"], rows, time_resolution="hour")
    assert [
        [raw, _value(stay, "admit", "%Y-%m-%d %H:%M"), why]
        for (raw, *_), (stay, why) in zip(hours_table, stays)
    ] == hours_table


@pytest.mark.parametrize(
    "date_format, discharge, answer",
    [("%m/%d/%Y", "12/31/2050", 1), ("%d/%m/%Y", "31/12/2050", 2)],
)
def test_date_formats(date_formats_table, date_format, discharge, answer):
    rows  = [[raw, discharge] for raw, *_ in date_formats_table]
    stays = _clean(
        ["admit", "discharge"], rows, input_date_format=date_format
    )
    assert [
        [row[0], _value(stay, "admit")]
        for row, (stay, _) in zip(date_formats_table, stays)
    ] == [[row[0], row[answer]] for row in date_formats_table]


def _check_stays(table, raw_cols, **rules):
    """For the tables with the dates, where a stay is kept or rejected."""
    n   = len(raw_cols)
    got = []
    for row, (stay, why) in zip(table, _clean(raw_cols, table, **rules)):
        dates = _dates(stay)
        # the dates of the raw stay, without the time
        admit, discharge = (row[raw_cols.index(c)] for c in DATE_COLS)
        if dates == f"{admit} to {discharge}" and row[n] == "the same":
            dates = "the same"
        got.append([*row[:n], dates, why])
    assert got == table


def test_start_and_end(start_and_end_table):
    _check_stays(start_and_end_table, DATE_COLS)


def test_start_and_end_repaired(start_and_end_repaired_table):
    _check_stays(
        start_and_end_repaired_table,
        DATE_COLS,
        coalesce_dates=True,
        causality_errors="swap",
    )


def test_date_limits(date_limits_table):
    _check_stays(
        date_limits_table,
        DATE_COLS,
        date_floor="2022-01-01",
        date_ceiling="2022-12-31",
    )


def test_duplicates(duplicates_table):
    _check_stays(duplicates_table, ["person", *DATE_COLS, "dx"])


def test_dropped_column(dropped_column_table):
    _check_stays(dropped_column_table, ["person", *DATE_COLS, "insurer"])


def test_kept_column(kept_column_table):
    _check_stays(
        kept_column_table,
        ["person", *DATE_COLS, "insurer"],
        drop_columns_not_in_semantics=False,
    )
