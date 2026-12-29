"""
log_utils: the raw rows that something happened to, and why.

The data and the log are made up, and every expected answer is typed by
hand.
"""
from __future__ import annotations

import pandas as pd
import pytest

from eventus.cleaners.log_utils import find_raw_rows


@pytest.fixture
def data():
    """Five raw rows. The index repeats: rows are found by position."""
    return pd.DataFrame(
        {"person": [10, 11, 12, 13, 14], "dx": ["a", "b", "c", "d", None]},
        index=[7, 7, 7, 7, 7],
    )


@pytest.fixture
def log():
    """What happened to the rows of data. Nothing happened to row 2."""
    columns = ["original_row", "step", "action", "reason", "merged_into"]
    lines = [
        # row 4 was changed, and then rejected for two reasons
        [4, "missing_names", "changed", "missing_in_dx", None],
        [4, "missing_dates", "rejected", "null_start_date", None],
        [4, "missing_dates", "rejected", "null_end_date", None],
        # row 0 was changed in two steps
        [0, "finer_than_resolution", "changed", "rounded_down", None],
        [0, "causality", "changed", "end_before_start_swapped", None],
        [1, "duplicates", "rejected", "duplicate_row", None],
        [3, "close_in_time", "merged", "adjacent", 0],
    ]
    return pd.DataFrame(lines, columns=columns)


def _as_lists(rows) -> list:
    return [list(row) for row in rows.itertuples(name=None)]


def test_rejected_rows(data, log):
    rows = find_raw_rows(data, log, "rejected")
    assert rows.columns.tolist() == [
        "person", "dx", "cleaning_step", "cleaning_reason"
    ]
    assert rows.index.name == "original_row"
    # two reasons are joined, in the order of the log
    assert _as_lists(rows.drop(columns="dx")) == [
        [4, 14, "missing_dates", "null_start_date | null_end_date"],
        [1, 11, "duplicates", "duplicate_row"],
    ]


def test_changed_rows(data, log):
    # row 0 is there twice, once for each step
    rows = find_raw_rows(data, log, "changed")
    assert _as_lists(rows.drop(columns="dx")) == [
        [4, 14, "missing_names", "missing_in_dx"],
        [0, 10, "finer_than_resolution", "rounded_down"],
        [0, 10, "causality", "end_before_start_swapped"],
    ]


def test_nothing_happened(data, log):
    """An empty table with every column, not an error."""
    rows = find_raw_rows(data, log.iloc[:0], "rejected")
    assert rows.empty
    assert rows.columns.tolist() == [
        "person", "dx", "cleaning_step", "cleaning_reason"
    ]
    assert rows.index.name == "original_row"


def test_the_data_and_the_log_are_not_changed(data, log):
    before = data.copy(), log.copy()
    rows   = find_raw_rows(data, log, "rejected")
    rows["person"] = 0
    pd.testing.assert_frame_equal(data, before[0])
    pd.testing.assert_frame_equal(log, before[1])
