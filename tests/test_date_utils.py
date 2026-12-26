"""Reading dates: the same thing always comes out."""
from __future__ import annotations

import datetime

import numpy as np
import pandas as pd
import pytest

from eventus.contracts import DATE_FORMATS
from eventus.date_utils import read_dates, round_down_to_resolution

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


def _read(values, resolution="day", **options):
    column = pd.Series(values, name="visit_date")
    return read_dates(column, resolution, PREFIX, **options)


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
    dates = _read([value, None], date_format=date_format)
    assert _as_text(dates) == ["2022-01-02 00:00:00", None]


def test_original_format_is_the_only_one_read():
    dates = _read(["01/31/2022", "2022-01-31"], date_format="%m/%d/%Y")
    assert _as_text(dates) == ["2022-01-31 00:00:00", None]
