"""Reading dates: the same thing always comes out."""
from __future__ import annotations

import datetime

import numpy as np
import pandas as pd
import pytest

from eventus.contracts import DATE_FORMATS
from eventus.date_utils import (
    find_coarser,
    read_dates,
    read_raw_dates,
    round_down_to_resolution,
    write_date_example
)

PREFIX = "[Events] Error"
EVERY_PART = "2022-01-31 10:45:30"

# EVERY_PART, rounded down to each resolution
ROUNDED = {
    "day":    "2022-01-31 00:00:00",
    "hour":   "2022-01-31 10:00:00",
    "minute": "2022-01-31 10:45:00",
    "second": "2022-01-31 10:45:30",
}

every_resolution = pytest.mark.parametrize("resolution", list(DATE_FORMATS))


def _read(values, resolution="day"):
    column = pd.Series(values, name="visit_date")
    return read_dates(column, resolution, PREFIX)


def _read_raw(values, **options):
    """Read, and return the dates as text and how they were written."""
    column = pd.Series(values, name="visit_date")
    raw    = read_raw_dates(column, PREFIX, **options)
    return _as_text(raw["dates"]), _none_if_missing(raw["written_as"])


def _none_if_missing(values):
    return [None if pd.isna(v) else v for v in values]


def _as_text(dates):
    return [None if pd.isna(d) else str(d) for d in dates]


# ── What comes out ────────────────────────────────────────────────────────


@every_resolution
def test_text_in_the_fixed_format(resolution, recwarn):
    text = pd.Timestamp(EVERY_PART).strftime(DATE_FORMATS[resolution])
    assert _as_text(_read([text], resolution)) == [ROUNDED[resolution]]
    assert len(recwarn) == 0


@pytest.mark.parametrize(
    "values",
    [
        ["2022-01-31"],
        [" 2022-01-31 "],
        [datetime.date(2022, 1, 31)],
        [datetime.datetime(2022, 1, 31)],
        [np.datetime64("2022-01-31")],
        [pd.Timestamp("2022-01-31")],
        pd.to_datetime(["2022-01-31"]).astype("datetime64[ns]"),
        pd.Series(["2022-01-31"], dtype="category"),
    ],
)
def test_the_type_is_always_the_same(values):
    dates = _read(values)
    assert dates.dtype == "datetime64[s]"
    assert _as_text(dates) == ["2022-01-31 00:00:00"]


def test_text_and_real_dates_can_be_mixed():
    dates = _read(["2022-01-31", datetime.date(2022, 2, 1), None])
    assert _as_text(dates) == [
        "2022-01-31 00:00:00", "2022-02-01 00:00:00", None
    ]


def test_index_and_name_are_kept_and_the_column_is_not_changed():
    column = pd.Series(["2022-01-31", "x"], index=[7, 7], name="visit_date")
    dates = read_dates(column, "day", PREFIX)
    assert list(dates.index) == [7, 7]
    assert dates.name == "visit_date"
    assert list(column) == ["2022-01-31", "x"]


@pytest.mark.parametrize("values", [[], [None, None], [np.nan], [pd.NaT]])
def test_nothing_to_read(values):
    dates = _read(values)
    assert len(dates) == len(values) and dates.isna().all()
    assert dates.dtype == "datetime64[s]"


# ── Finer, or not fine enough ─────────────────────────────────────────────


@every_resolution
def test_round_down(resolution):
    dates = pd.to_datetime(pd.Series([EVERY_PART + ".9", None]))
    rounded = round_down_to_resolution(dates, resolution)
    assert _as_text(rounded) == [ROUNDED[resolution], None]


@pytest.mark.parametrize(
    "value",
    [
        "2022-01-31 10:45",
        "2022-01-31T10:45:30",
        "2022-01-31 10:45:30.123",
        pd.Timestamp(EVERY_PART),
    ],
)
def test_finer_dates_are_rounded_down_with_a_warning(value):
    message = r"\[Events\] Warning: 'visit_date' has 1 date\(s\) finer"
    with pytest.warns(UserWarning, match=message):
        dates = _read([value, "2022-02-01"])
    assert _as_text(dates) == ["2022-01-31 00:00:00", "2022-02-01 00:00:00"]


def test_midnight_is_not_finer_than_a_day(recwarn):
    assert _as_text(_read(["2022-01-31 00:00:00"])) == ["2022-01-31 00:00:00"]
    assert len(recwarn) == 0


@pytest.mark.parametrize(
    "resolution, text",
    [
        ("hour", "2022-01-31"),
        ("minute", "2022-01-31"),
        ("second", "2022-01-31 10:45"),
    ],
)
def test_text_that_is_not_fine_enough_is_missing(resolution, text):
    assert _read([text], resolution).isna().all()


def test_a_real_date_without_a_time_is_midnight():
    dates = _read([datetime.date(2022, 1, 31)], "hour")
    assert _as_text(dates) == ["2022-01-31 00:00:00"]


# ── What cannot be read ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    "text", ["", "  ", "soon", "01/02/2022", "2022-02-30", "20220131"]
)
def test_other_text_is_missing(text):
    dates = _read([text, "2022-01-31"])
    assert _as_text(dates) == [None, "2022-01-31 00:00:00"]


@pytest.mark.parametrize("value", [20220131, 44592, 1.5, True, [1]])
def test_numbers_are_not_dates(value):
    with pytest.raises(TypeError, match="must have dates") as error:
        _read([value, None])
    assert str(error.value).startswith(f"{PREFIX}: 'visit_date'")
    assert "'2022-01-31'" in str(error.value)


@pytest.mark.parametrize(
    "values",
    [
        ["2022-01-31T10:45:30-05:00"],
        ["2022-01-31 10:45Z"],
        [pd.Timestamp("2022-01-31", tz="UTC"), "2022-01-31"],
        pd.to_datetime(["2022-01-31"]).tz_localize("UTC"),
    ],
)
def test_time_zones_are_refused(values):
    with pytest.raises(ValueError, match="'visit_date' has dates with a time"):
        _read(values)


# ── Reading only, for the cleaners ────────────────────────────────────────


@pytest.mark.parametrize(
    "value, date, written_as",
    [
        ("2022-01-31", "2022-01-31 00:00:00", "day"),
        ("2022-01-31 10:45", "2022-01-31 10:45:00", "minute"),
        # on the hour, but the minutes were given
        ("2022-01-31 10:00", "2022-01-31 10:00:00", "minute"),
        ("2022-01-31T10:45:30", "2022-01-31 10:45:30", "second"),
        # midnight, but the time was given
        ("2022-01-31 00:00:00", "2022-01-31 00:00:00", "second"),
        ("2022-01-31 10:45:30.5", "2022-01-31 10:45:30.500000", "second"),
        (datetime.date(2022, 1, 31), "2022-01-31 00:00:00", "day"),
        (pd.Timestamp("2022-01-31"), "2022-01-31 00:00:00", "second"),
        ("hello", None, None),
        ("", None, None),
        (None, None, None),
    ],
)
def test_read_raw_dates(value, date, written_as, recwarn):
    # next to a date that is always read, so the columns are mixed
    dates, written = _read_raw([value, "2022-02-01"])
    assert dates == [date, "2022-02-01 00:00:00"]
    assert written == [written_as, "day"]
    # nothing is rounded, so there is nothing to warn about
    assert len(recwarn) == 0


def test_a_column_of_real_dates_is_always_written_to_the_second():
    column = pd.to_datetime(["2022-01-31", None])
    assert _read_raw(column) == (
        ["2022-01-31 00:00:00", None], ["second", None]
    )


def test_raw_index_is_kept_and_the_column_is_not_changed():
    column = pd.Series(["2022-01-31", "hello"], index=[7, 3])
    raw    = read_raw_dates(column, PREFIX)
    assert raw.index.tolist() == [7, 3]
    assert raw.columns.tolist() == ["dates", "written_as"]
    assert column.tolist() == ["2022-01-31", "hello"]


@pytest.mark.parametrize("values", [[], [None, None]])
def test_nothing_raw_to_read(values):
    assert _read_raw(values) == ([None] * len(values), [None] * len(values))


def test_numbers_need_a_format_and_the_hint_says_so():
    with pytest.raises(TypeError) as error:
        _read_raw([20220131], hint="Give their format.")
    assert str(error.value) == (
        f"{PREFIX}: 'visit_date' must have dates, got int 20220131. "
        f"Give their format."
    )


def test_raw_time_zones_are_refused():
    with pytest.raises(ValueError, match="'visit_date' has dates with a time"):
        _read_raw(["2022-01-31 10:45Z"])


@pytest.mark.parametrize(
    "date_format, expected",
    [
        # the same date, with the day and the month the other way around
        ("%m/%d/%Y", "01/02/2022 is January 2, 2022"),
        ("%d/%m/%Y", "02/01/2022 is January 2, 2022"),
        ("%d.%m.%y", "02.01.22 is January 2, 2022"),
        ("%Y%m%d", "20220102 is January 2, 2022"),
        ("%d-%b-%Y", "02-Jan-2022 is January 2, 2022"),
        ("%m/%d/%Y %H", "01/02/2022 15 is January 2, 2022, 15:00"),
        ("%m/%d/%Y %H:%M", "01/02/2022 15:30 is January 2, 2022, 15:30"),
        ("%m/%d/%Y %H:%M:%S",
         "01/02/2022 15:30:45 is January 2, 2022, 15:30:45"),
        ("%m/%d/%Y %I:%M %p",
         "01/02/2022 03:30 PM is January 2, 2022, 15:30"),
        # with no AM or PM, 3 is read as 3 in the morning
        ("%m/%d/%Y %I:%M", "01/02/2022 03:30 is January 2, 2022, 03:30"),
    ],
)
def test_write_date_example(date_format, expected):
    assert write_date_example(date_format) == expected


@pytest.mark.parametrize(
    "resolution, expected",
    [
        ("day", [False, False, False, False, False]),
        ("hour", [True, False, False, False, False]),
        ("minute", [True, True, False, False, False]),
        ("second", [True, True, True, False, False]),
    ],
)
def test_find_coarser(resolution, expected):
    written_as = pd.Series(["day", "hour", "minute", "second", None])
    assert find_coarser(written_as, resolution).tolist() == expected


# ── Original format given ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    "date_format, value",
    [
        ("%m/%d/%Y", "01/02/2022"),
        ("%m/%d/%Y", " 01/02/2022 "),
        ("%d/%m/%Y", "02/01/2022"),
        ("%Y%m%d", "20220102"),
        ("%Y%m%d", 20220102),
        ("%Y%m%d", 20220102.0),
    ],
)
def test_original_format(date_format, value):
    dates, written = _read_raw([value, None], input_date_format=date_format)
    assert dates == ["2022-01-02 00:00:00", None]
    assert written == ["day", None]


def test_original_format_is_the_only_one_read():
    dates, written = _read_raw(
        ["01/31/2022", "2022-01-31"], input_date_format="%m/%d/%Y"
    )
    assert dates == ["2022-01-31 00:00:00", None]
    assert written == ["day", None]


@pytest.mark.parametrize(
    "date_format, value, written_as",
    [
        ("%m/%d/%Y %H", "01/31/2022 10", "hour"),
        ("%m/%d/%Y %I %p", "01/31/2022 10 AM", "hour"),
        ("%m/%d/%Y %H:%M", "01/31/2022 10:00", "minute"),
        ("%m/%d/%Y %H:%M:%S", "01/31/2022 10:00:00", "second"),
    ],
)
def test_original_format_with_a_time(date_format, value, written_as):
    dates, written = _read_raw([value], input_date_format=date_format)
    assert dates == ["2022-01-31 10:00:00"]
    assert written == [written_as]
