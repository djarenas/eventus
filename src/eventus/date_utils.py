"""
date_utils.py
Reads dates, so that every part of eventus gets the same thing: real
dates, rounded down to the time_resolution of the semantics.
"""
from __future__ import annotations

import datetime
import warnings

import numpy as np
import pandas as pd

from eventus.contracts import DATE_FORMATS

# Ends in Z, +05:00, or -0500, after a time
_TIME_ZONE = r"\d{2}:\d{2}.*(?:Z|[+-]\d{2}:?\d{2})$"


def read_dates(
    column:          pd.Series,
    time_resolution: str,
    error_prefix:    str,
    date_format:     str | None = None,
    stacklevel:      int = 4,
) -> pd.Series:
    """
    Turn a column into real dates, rounded down to time_resolution.

    Text must be written as in DATE_FORMATS. Text that is finer than
    time_resolution is rounded down, with a warning. Text that is blank,
    cannot be read, or is not fine enough becomes missing (NaT).

    Parameters
    ----------
    column : pd.Series
        Text, real dates, or a mix of both.

    time_resolution : str
        'day', 'hour', 'minute', or 'second'.

    error_prefix : str
        Start of every error, naming the class that called.

    date_format : str | None
        How the original data writes its dates, e.g. '%m/%d/%Y'. If
        given, it is the only format that is read, and numbers such as
        20220131 are allowed.

    stacklevel : int
        How far up the line to blame in a warning is. 4 is the line that
        created the object that called. Add 1 for each class in between.

    Raises
    ------
    TypeError
        If the column has numbers, or anything else that is not a date.
    ValueError
        If a date has a time zone.
    """
    if isinstance(column.dtype, pd.DatetimeTZDtype):
        _raise_time_zone(column.name, column.dropna().iloc[:1], error_prefix)
    if pd.api.types.is_datetime64_dtype(column):
        return _round_down_and_warn(
            column, time_resolution, error_prefix, stacklevel
        )

    values  = column.astype(object)
    given   = column.notna().to_numpy()
    is_text = values.map(lambda v: isinstance(v, str)).to_numpy(dtype=bool)
    is_date = given & values.map(
        lambda v: isinstance(v, (datetime.date, np.datetime64))
    ).to_numpy(dtype=bool)
    other   = given & ~is_text & ~is_date

    dates = pd.Series(
        pd.NaT, index=column.index, name=column.name, dtype="datetime64[us]"
    )
    if is_date.any():
        real  = [pd.Timestamp(v) for v in values[is_date]]
        zoned = [v for v in real if v.tzinfo is not None]
        if zoned:
            _raise_time_zone(column.name, zoned, error_prefix)
        dates[is_date] = np.array(real, dtype="datetime64[us]")

    if date_format is not None:
        rest = is_text | other
        dates[rest] = pd.to_datetime(
            values[rest].map(_as_text), format=date_format, errors="coerce"
        ).to_numpy()
    else:
        if other.any():
            _raise_not_a_date(
                column.name, values[other].iloc[0], time_resolution,
                error_prefix,
            )
        text  = values[is_text].astype(str).str.strip()
        zoned = text[text.str.contains(_TIME_ZONE, regex=True)]
        if not zoned.empty:
            _raise_time_zone(column.name, zoned, error_prefix)
        dates[is_text] = _read_text(text, time_resolution).to_numpy()

    return _round_down_and_warn(
        dates, time_resolution, error_prefix, stacklevel
    )


def round_down_to_resolution(
    dates: pd.Series, time_resolution: str
) -> pd.Series:
    """
    Drop whatever is finer than time_resolution.

    The result always has the same type, datetime64[s].
    """
    step = pd.Timedelta(1, unit=time_resolution)
    return dates.dt.floor(step).dt.as_unit("s")


# ── Helpers ───────────────────────────────────────────────────────────────


def _as_text(value) -> str:
    """Write a number without decimals: a blank row makes 20220131 a float."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _read_text(text: pd.Series, time_resolution: str) -> pd.Series:
    """Read text written at time_resolution or finer. The rest is NaT."""
    # 2022-01-31T10:45 is the same as 2022-01-31 10:45
    text  = text.str.replace(r"(\d)T(\d)", r"\1 \2", regex=True)
    start = list(DATE_FORMATS).index(time_resolution)
    fine_enough = [
        *list(DATE_FORMATS.values())[start:],
        DATE_FORMATS["second"] + ".%f",  # parts of a second
    ]
    dates = pd.Series(pd.NaT, index=text.index, dtype="datetime64[us]")
    for date_format in fine_enough:
        unread = dates.isna().to_numpy()
        dates[unread] = pd.to_datetime(
            text[unread], format=date_format, errors="coerce"
        ).to_numpy()
    return dates


def _round_down_and_warn(
    dates: pd.Series, time_resolution: str, error_prefix: str, stacklevel: int
) -> pd.Series:
    """Round down, and warn if that changed any date."""
    rounded = round_down_to_resolution(dates, time_resolution)
    changed = int((dates.notna() & (rounded != dates)).sum())
    if changed:
        warnings.warn(
            f"{error_prefix.replace('Error', 'Warning')}: "
            f"'{dates.name}' has {changed:,} date(s) finer than "
            f"time_resolution '{time_resolution}'. They were rounded down.",
            UserWarning,
            stacklevel=stacklevel,
        )
    return rounded


def _raise_not_a_date(
    name, value, time_resolution: str, error_prefix: str
) -> None:
    """Raise because a value is a number, or not a date at all."""
    example = datetime.datetime(2022, 1, 31, 10, 45, 30)
    raise TypeError(
        f"{error_prefix}: '{name}' must have dates, got "
        f"{type(value).__name__} {value!r}. "
        f"Write them like '{example.strftime(DATE_FORMATS[time_resolution])}'"
    )


def _raise_time_zone(name, dates, error_prefix: str) -> None:
    """Raise because some dates have a time zone."""
    examples = [str(d) for d in list(dates)[:1]]
    raise ValueError(
        f"{error_prefix}: '{name}' has dates with a time zone, "
        f"e.g. {examples}. Remove the time zone first."
    )
