"""
date_utils.py
Methods to read dates, so that it remains consistent across eventus.

read_raw_dates() is for the cleaners. It only reads, so that the cleaner can
record which dates were finer or coarser than the time_resolution.

read_dates() is for the data objects. It gives real dates, rounded down to
the time_resolution of the semantics.
"""
from __future__ import annotations

import datetime
import warnings

import numpy as np
import pandas as pd

import eventus.contracts as contracts

# Ends in Z, +05:00, or -0500, after a time
_TIME_ZONE = r"\d{2}:\d{2}.*(?:Z|[+-]\d{2}:?\d{2})$"


def read_raw_dates(
    column:            pd.Series,
    error_prefix:      str,
    input_date_format: str | None = None,
    hint:              str = "",
) -> pd.DataFrame:
    """
    Turn a column into real dates, with a second column for how precisely
    each one was written.

    Nothing is rounded. What is blank or cannot be read becomes NaT in
    dates, and None in written_as.

    Parameters
    ----------
    column : pd.Series
        Text, real dates, or a mix of both.

    error_prefix : str
        Start of every error, naming the class that called.

    input_date_format : str | None
        How the original data writes its dates, e.g. '%m/%d/%Y'. If
        given, it is the only format that is read, and numbers such as
        20220131 are allowed. If None, text can be written in any of the
        DATE_FORMATS.

    hint : str
        How to fix a column that has numbers. The end of that error.

    Returns
    -------
    pd.DataFrame
        One row for each value of the column, with the same index:

        - dates: the real date, or NaT.
        - written_as: 'day', 'hour', 'minute', or 'second', or None if
          there is no date. A real date with a time is always 'second',
          because midnight looks the same as a time that was never given.

    Raises
    ------
    TypeError
        If the column has numbers, or anything else that is not a date.
    ValueError
        If a date has a time zone.
    """
    if isinstance(column.dtype, pd.DatetimeTZDtype):
        _raise_time_zone(column.name, column.dropna().iloc[:1], error_prefix)

    raw = pd.DataFrame(
        {
            "dates":      pd.Series(pd.NaT, column.index, "datetime64[us]"),
            "written_as": pd.Series(None, column.index, object),
        }
    )
    if pd.api.types.is_datetime64_dtype(column):
        raw["dates"] = column
        raw.loc[column.notna().to_numpy(), "written_as"] = "second"
        return raw

    values  = column.astype(object)
    given   = column.notna().to_numpy()
    is_text = values.map(lambda v: isinstance(v, str)).to_numpy(dtype=bool)
    is_date = given & values.map(
        lambda v: isinstance(v, (datetime.date, np.datetime64))
    ).to_numpy(dtype=bool)
    other   = given & ~is_text & ~is_date

    if is_date.any():
        real  = [pd.Timestamp(v) for v in values[is_date]]
        zoned = [v for v in real if v.tzinfo is not None]
        if zoned:
            _raise_time_zone(column.name, zoned, error_prefix)
        raw.loc[is_date, "dates"] = np.array(real, dtype="datetime64[us]")
        raw.loc[is_date, "written_as"] = [
            "second" if isinstance(v, (datetime.datetime, np.datetime64))
            else "day"
            for v in values[is_date]
        ]

    if input_date_format is not None:
        rest  = is_text | other
        dates = pd.to_datetime(
            values[rest].map(_as_text),
            format=input_date_format,
            errors="coerce"
        )
        raw.loc[rest, "dates"] = dates.to_numpy()
        raw.loc[rest, "written_as"] = np.where(
            dates.notna(), _find_resolution(input_date_format), None
        )
    else:
        if other.any():
            _raise_not_a_date(
                column.name, values[other].iloc[0], error_prefix, hint
            )
        text  = values[is_text].astype(str).str.strip()
        zoned = text[text.str.contains(_TIME_ZONE, regex=True)]
        if not zoned.empty:
            _raise_time_zone(column.name, zoned, error_prefix)
        read = _read_text(text)
        raw.loc[is_text, "dates"]      = read["dates"].to_numpy()
        raw.loc[is_text, "written_as"] = read["written_as"].to_numpy()

    return raw


def read_dates(
    column:          pd.Series,
    time_resolution: str,
    error_prefix:    str,
    stacklevel:      int = 4,
) -> pd.Series:
    """
    Turn a column into real dates, rounded down to time_resolution.

    Text must be written as one of the options in contracts.DATE_FORMATS.

    Text that is finer than time_resolution is rounded down, with a
    warning. Text that is blank, cannot be read, or is not fine enough
    becomes missing (NaT).

    Parameters
    ----------
    column : pd.Series
        Text, real dates, or a mix of both.

    time_resolution : str
        'day', 'hour', 'minute', or 'second'.

    error_prefix : str
        Start of every error, naming the class that called.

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
    example = datetime.datetime(2022, 1, 31, 10, 45, 30)
    written = example.strftime(contracts.DATE_FORMATS[time_resolution])
    raw     = read_raw_dates(
        column, error_prefix, hint=f"Write them like '{written}'"
    )
    # only text: a real date without a time is midnight
    is_text = column.map(lambda v: isinstance(v, str)).to_numpy(dtype=bool)
    coarser = find_coarser(raw["written_as"], time_resolution).to_numpy()
    dates   = raw["dates"].mask(is_text & coarser).rename(column.name)
    return _round_down_and_warn(
        dates, time_resolution, error_prefix, stacklevel
    )


def write_date_example(date_format: str) -> str:
    """
    Show how a date_format is read, e.g. '01/02/2022 is January 2, 2022'.

    The day and the month can be confused in this date, so a person sees at
    once if the format has them the wrong way around.
    """
    text = datetime.datetime(2022, 1, 2, 15, 30, 45).strftime(date_format)
    read = datetime.datetime.strptime(text, date_format)
    time = {
        "day":    "",
        "hour":   ", %H:00",
        "minute": ", %H:%M",
        "second": ", %H:%M:%S"
    }[_find_resolution(date_format)]
    return (
        f"{text} is {read.strftime('%B')} {read.day}, {read.year}"
        f"{read.strftime(time)}"
    )


def find_coarser(written_as: pd.Series, time_resolution: str) -> pd.Series:
    """
    Find the dates that were written coarser than time_resolution.

    written_as comes from read_raw_dates(). Dates that are missing are
    not coarser.
    """
    resolutions = list(contracts.DATE_FORMATS)  # coarsest first
    return written_as.isin(resolutions[:resolutions.index(time_resolution)])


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


def _read_text(text: pd.Series) -> pd.DataFrame:
    """Read text written in any of the DATE_FORMATS. The rest is missing."""
    # 2022-01-31T10:45 is the same as 2022-01-31 10:45
    text = text.str.replace(r"(\d)T(\d)", r"\1 \2", regex=True)
    # finest first, so 10:00 is written to the minute, not to the hour
    formats = [
        # parts of a second, such as 10:45:30.5
        ("second", contracts.DATE_FORMATS["second"] + ".%f"),
        *reversed(contracts.DATE_FORMATS.items()),
    ]
    dates      = pd.Series(pd.NaT, index=text.index, dtype="datetime64[us]")
    written_as = pd.Series(None, index=text.index, dtype=object)
    for resolution, date_format in formats:
        unread        = dates.isna().to_numpy()
        dates[unread] = pd.to_datetime(
            text[unread], format=date_format, errors="coerce"
        ).to_numpy()
        written_as[unread & dates.notna().to_numpy()] = resolution
    return pd.DataFrame({"dates": dates, "written_as": written_as})


def _find_resolution(date_format: str) -> str:
    """Find the finest part of a date that date_format writes."""
    sample = datetime.datetime(2001, 11, 22, 10, 33, 44)
    read   = datetime.datetime.strptime(
        sample.strftime(date_format), date_format
    )
    for part in ("second", "minute", "hour"):
        if getattr(read, part) == getattr(sample, part):
            return part
    return "day"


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


def _raise_not_a_date(name, value, error_prefix: str, hint: str) -> None:
    """Raise because a value is a number, or not a date at all."""
    message = (
        f"{error_prefix}: '{name}' must have dates, got "
        f"{type(value).__name__} {value!r}. {hint}"
    )
    raise TypeError(message.strip())


def _raise_time_zone(name, dates, error_prefix: str) -> None:
    """Raise because some dates have a time zone."""
    examples = [str(d) for d in list(dates)[:1]]
    raise ValueError(
        f"{error_prefix}: '{name}' has dates with a time zone, "
        f"e.g. {examples}. Remove the time zone first."
    )
