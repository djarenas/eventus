"""
missing_utils.py
Methods to find and write missing data, so that it remains consistent
across eventus. What a missing value is, for each type of column, is in
contracts.MISSING_VALUES.

find_missing() is for every part of eventus.

replace_missing_names() is for the cleaners. Raw data can write a missing
value in many ways, such as 'N/A' or -99; clean data has only one.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import eventus.contracts as contracts


def find_missing(column: pd.Series) -> pd.Series:
    """
    Find the missing values of a column: True where one is missing.

    Empty text, or text with only spaces, is missing too.
    """
    is_empty = column.map(lambda v: isinstance(v, str) and not v.strip())
    return column.isna() | is_empty.astype(bool)


def replace_missing_names(
    column: pd.Series, missing_names: list[str | int | float]
) -> pd.Series:
    """
    Replace every way of writing a missing value with the one in contracts.

    A name must match the whole value exactly, apart from spaces around it:
    'N/A' does not match 'n/a'. Numbers and text are the same: -99 matches
    '-99' and -99.0.

    Parameters
    ----------
    column : pd.Series
        Any type of column. It is not changed.

    missing_names : list[str | int | float]
        How the raw data writes a missing value, e.g. ['N/A', -99]. Empty
        text is always replaced.

    Returns
    -------
    pd.Series
        A new column with the same index. Whole numbers with a missing
        value become decimals, because pandas cannot hold a NaN otherwise.
    """
    names   = {_as_text(name) for name in missing_names}
    missing = find_missing(column) | column.map(_as_text).isin(names)

    if column.dtype == object:
        # one cell at a time, so the other ones keep their type
        replaced = column.copy()
        replaced[missing.to_numpy()] = contracts.MISSING_VALUES["text"]
        return replaced
    # pandas writes NaN, or NaT in a column of dates
    return column.mask(missing)


def _as_text(value) -> str:
    """Write a value as text. -99.0 is written as -99."""
    if isinstance(value, (float, np.floating)) and value.is_integer():
        value = int(value)
    return str(value).strip()
