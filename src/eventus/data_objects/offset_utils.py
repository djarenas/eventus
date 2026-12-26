"""
offset_utils.py
Counting days, months, or years from the date of an event.
"""
from __future__ import annotations

import numbers
import warnings

import pandas as pd

VALID_UNITS = ("days", "months", "years")


def validate_offsets(
    offset_start, offset_end, unit, error_prefix: str
) -> None:
    """Raise if the offsets are not whole numbers in order."""
    if unit not in VALID_UNITS:
        raise ValueError(
            f"{error_prefix}: unit must be one of {list(VALID_UNITS)}, "
            f"got {unit!r}"
        )
    validate_whole_number(offset_start, "offset_start", error_prefix)
    validate_whole_number(offset_end, "offset_end", error_prefix)
    if offset_start > offset_end:
        raise ValueError(
            f"{error_prefix}: offset_start ({offset_start}) must not be "
            f"after offset_end ({offset_end})"
        )


def validate_whole_number(value, name: str, error_prefix: str) -> None:
    """Raise if value is not a whole number."""
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise TypeError(
            f"{error_prefix}: {name} must be a whole number, "
            f"got {type(value).__name__} {value!r}"
        )


def add_offset(
    dates: pd.Series, offset: int, unit: str, error_prefix: str
) -> pd.Series:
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
                f"{error_prefix.replace('Error', 'Warning')}: "
                f"{len(changed):,} date(s) do not exist after adding "
                f"{offset} {unit}, e.g. {changed.iloc[0].date()}. The last "
                f"day of the month was used.",
                UserWarning,
                stacklevel=3,
            )
    return moved
