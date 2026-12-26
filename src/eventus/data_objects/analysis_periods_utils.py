"""
analysis_periods_utils.py
The date arithmetic behind the ways to build AnalysisPeriods.
"""
from __future__ import annotations

import numbers
import warnings

import pandas as pd

import eventus.data_objects.data_objects_utils as utils
from eventus.date_utils import read_dates

VALID_UNITS = ("days", "months", "years")

# The oldest age that is accepted, in each unit
_MAX_AGE = {"months": 1440, "years": 120}


# ── Checks ────────────────────────────────────────────────────────────────


def validate_offsets(
    offset_start, offset_end, unit, error_prefix: str
) -> None:
    """Raise if the offsets are not whole numbers in order."""
    if unit not in VALID_UNITS:
        raise ValueError(
            f"{error_prefix}: unit must be one of {list(VALID_UNITS)}, "
            f"got {unit!r}"
        )
    _validate_whole_number(offset_start, "offset_start", error_prefix)
    _validate_whole_number(offset_end, "offset_end", error_prefix)
    if offset_start > offset_end:
        raise ValueError(
            f"{error_prefix}: offset_start ({offset_start}) must not be "
            f"after offset_end ({offset_end})"
        )


def validate_ages(age_start, age_end, age_unit, error_prefix: str) -> None:
    """Raise if the ages are not whole numbers in order, or too old."""
    if age_unit not in _MAX_AGE:
        raise ValueError(
            f"{error_prefix}: age_unit must be one of {list(_MAX_AGE)}, "
            f"got {age_unit!r}"
        )
    for name, age in [("age_start", age_start), ("age_end", age_end)]:
        _validate_whole_number(age, name, error_prefix)
        if not 0 <= age <= _MAX_AGE[age_unit]:
            raise ValueError(
                f"{error_prefix}: {name} must be between 0 and "
                f"{_MAX_AGE[age_unit]} {age_unit}, got {age}"
            )
    if age_start >= age_end:
        raise ValueError(
            f"{error_prefix}: age_start ({age_start}) must be less than "
            f"age_end ({age_end})"
        )


def _validate_whole_number(value, name: str, error_prefix: str) -> None:
    """Raise if value is not a whole number."""
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise TypeError(
            f"{error_prefix}: {name} must be a whole number, "
            f"got {type(value).__name__} {value!r}"
        )


# ── Dates ─────────────────────────────────────────────────────────────────


def read_one_date(value, name: str, error_prefix: str) -> pd.Timestamp:
    """Read one date that the user typed, such as start or end."""
    column = pd.Series([value], name=name, dtype=object)
    dates  = read_dates(column, "day", error_prefix)
    utils.validate_date_format(
        column, dates, "day", "Write it that way.", error_prefix
    )
    if dates.isna().any():
        raise ValueError(f"{error_prefix}: '{name}' is missing")
    return dates[0]


def add_offset(dates: pd.Series, offset: int, unit: str) -> pd.Series:
    """
    Move each date by a number of days, months, or years.

    A negative offset moves back. When the day does not exist, the last
    day of that month is used, with a warning: 2000-02-29 plus 18 years
    is 2018-02-28.
    """
    moved = dates + pd.DateOffset(**{unit: int(offset)})
    if unit != "days":
        changed = dates[moved.dt.day != dates.dt.day]
        if not changed.empty:
            warnings.warn(
                f"[AnalysisPeriods] Warning: {len(changed):,} date(s) do "
                f"not exist after adding {offset} {unit}, e.g. "
                f"{changed.iloc[0].date()}. The last day of the month was "
                f"used.",
                UserWarning,
                stacklevel=3,
            )
    return moved


def warn_future_dates(
    data: pd.DataFrame, start_col: str, end_col: str, entity_id_col: str
) -> None:
    """Warn if any period starts or ends in the future."""
    today = pd.Timestamp.today()
    for word, col in [("start", start_col), ("end", end_col)]:
        future = data[data[col] > today]
        if not future.empty:
            examples = future[entity_id_col].head(3).tolist()
            warnings.warn(
                f"[AnalysisPeriods] Warning: {len(future):,} period(s) "
                f"{word} in the future. Example entity IDs: {examples}. "
                f"Is this intentional (prospective study)?",
                UserWarning,
                stacklevel=4,
            )


# ── Words ─────────────────────────────────────────────────────────────────


def describe_offsets(
    offset_start: int, offset_end: int, unit: str, identity: str | None
) -> str:
    """Say in words how a period sits around an event."""
    event = f"'{identity}'" if identity else "the event"
    if offset_start >= 0:
        return f"{offset_start} to {offset_end} {unit} after {event}"
    if offset_end <= 0:
        return f"{-offset_start} to {-offset_end} {unit} before {event}"
    return (
        f"{-offset_start} {unit} before to {offset_end} {unit} after {event}"
    )
