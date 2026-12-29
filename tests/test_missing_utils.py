"""
missing_utils: what counts as missing, and how it is written.
"""
from __future__ import annotations

import datetime

import numpy as np
import pandas as pd
import pytest

import eventus.contracts as contracts
from eventus.missing_utils import find_missing, replace_missing_names

NAMES = ["N/A", -99]


def _kept(column) -> list:
    """The values, with None for each missing one."""
    return [None if pd.isna(v) else v for v in column]


# ── The contract ──────────────────────────────────────────────────────────


def test_pandas_reads_every_missing_value_as_missing():
    assert sorted(contracts.MISSING_VALUES) == ["date", "number", "text"]
    for value in contracts.MISSING_VALUES.values():
        assert pd.isna(value)
    assert contracts.MISSING_VALUES["date"] is pd.NaT
    # a word is only for joined text, where a blank cannot be seen
    assert contracts.MISSING_IN_JOINED_TEXT == "MISSING"


# ── Finding ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "values, expected",
    [
        (["flu", "", "  ", None, np.nan, "N/A"],
         [False, True, True, True, True, False]),
        ([1.5, np.nan, 0], [False, True, False]),
        ([datetime.date(2022, 1, 1), None], [False, True]),
        ([True, False], [False, False]),
        ([], []),
    ],
)
def test_find_missing(values, expected):
    missing = find_missing(pd.Series(values, dtype=object))
    assert missing.tolist() == expected
    assert missing.dtype == bool


def test_find_missing_dates():
    column = pd.Series(pd.to_datetime(["2022-01-01", None]), index=[7, 3])
    assert find_missing(column).to_dict() == {7: False, 3: True}


# ── Replacing ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "values, expected",
    [
        # exactly the same, apart from spaces around it
        (["N/A", " N/A ", "n/a", "N/A?", "flu"],
         [None, None, "n/a", "N/A?", "flu"]),
        # as text or as a number
        (["-99", "-99.0", "99"], [None, "-99.0", "99"]),
        ([-99, 5, 99], [None, 5, 99]),
        ([-99.0, 5.5, -99.5], [None, 5.5, -99.5]),
        # empty text, always
        (["", "  ", "x"], [None, None, "x"]),
        ([True, None], [True, None]),
    ],
)
@pytest.mark.parametrize("dtype", [None, object])
def test_replace_missing_names(values, expected, dtype):
    column   = pd.Series(values, dtype=dtype, name="dx")
    replaced = replace_missing_names(column, NAMES)
    assert _kept(replaced) == expected
    assert replaced.name == "dx"


def test_mixed_values_keep_their_type():
    day    = datetime.date(2022, 1, 1)
    column = pd.Series([5, "N/A", "5", day], dtype=object)
    kept   = _kept(replace_missing_names(column, NAMES))
    assert kept == [5, None, "5", day]
    assert type(kept[0]) is int


def test_dates_stay_dates():
    column   = pd.Series(pd.to_datetime(["2022-01-01", None]))
    replaced = replace_missing_names(column, NAMES)
    assert replaced.dtype == column.dtype
    assert replaced.iloc[1] is contracts.MISSING_VALUES["date"]


def test_the_column_is_not_changed_and_the_index_is_kept():
    column   = pd.Series(["N/A", "flu"], index=[5, 5], dtype=object)
    replaced = replace_missing_names(column, NAMES)
    assert column.tolist() == ["N/A", "flu"]
    assert replaced.index.tolist() == [5, 5]


def test_whole_numbers_stay_whole_if_none_is_missing():
    column = pd.Series([1, 2])
    assert replace_missing_names(column, NAMES).dtype == column.dtype
