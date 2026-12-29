"""
number_utils.py
Method to read numbers, so that it remains consistent across eventus.
"""
from __future__ import annotations

import numbers

import numpy as np
import pandas as pd

import eventus.contracts as contracts


def read_numbers(column: pd.Series) -> pd.Series:
    """
    Turn a column into real numbers. What is not a number becomes missing.

    Text must have only the number, with a point for the decimals: '20.5'.
    Nothing is guessed. '12 kg' has a unit, and '1,200' can be 1200, or 1.2
    in many countries, so neither is read.

    Parameters
    ----------
    column : pd.Series
        Text, numbers, or a mix of both. It is not changed.

    Returns
    -------
    pd.Series
        A new column with the same index. True, False, dates, and infinite
        numbers are not read either.
    """
    missing = contracts.MISSING_VALUES["number"]
    if not pd.api.types.is_numeric_dtype(column) or column.dtype == bool:
        # pandas would read True as 1, and a date as billions
        is_readable = column.map(
            lambda v: isinstance(v, (str, numbers.Real))
            and not isinstance(v, bool)
        ).astype(bool)
        column = pd.to_numeric(
            column.astype(object).where(is_readable, missing),
            errors="coerce"
        )
    return column.mask(column.isin([np.inf, -np.inf]))
