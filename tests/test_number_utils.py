"""
number_utils: what is read as a number, and what is not.
"""
from __future__ import annotations

import datetime

import numpy as np
import pandas as pd
import pytest

from eventus.number_utils import read_numbers


@pytest.mark.parametrize(
    "value, expected",
    [
        ("20.5", 20.5),
        (" 7 ", 7),
        ("-3", -3),
        ("1e3", 1000),
        (5, 5),
        (-3.5, -3.5),
        # not a number, or we would have to guess
        ("heavy", None),
        ("12 kg", None),
        ("1,200", None),
        ("20,5", None),
        ("5%", None),
        ("", None),
        ("inf", None),
        (np.inf, None),
        (True, None),
        (datetime.date(2022, 1, 1), None),
        (None, None),
    ],
)
def test_read_numbers(value, expected):
    # next to a number that is always read, so the column is mixed
    read = read_numbers(pd.Series([value, "8"], dtype=object, index=[3, 3]))
    assert pd.api.types.is_numeric_dtype(read)
    assert [None if pd.isna(v) else v for v in read] == [expected, 8]
    assert read.index.tolist() == [3, 3]


def test_columns_that_are_already_numbers():
    whole = pd.Series([1, 2], name="n")
    pd.testing.assert_series_equal(read_numbers(whole), whole)
    decimal = pd.Series([1.5, None, np.inf])
    assert read_numbers(decimal).isna().tolist() == [False, True, True]


@pytest.mark.parametrize(
    "column",
    [pd.Series([True, False]), pd.Series(pd.to_datetime(["2022-01-01"]))],
    ids=["true-or-false", "dates"],
)
def test_other_types_have_no_numbers(column):
    assert read_numbers(column).isna().all()


def test_the_column_is_not_changed():
    column = pd.Series(["5", "heavy"])
    read_numbers(column)
    assert column.tolist() == ["5", "heavy"]
