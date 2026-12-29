"""
merge_utils: which rows go together, and what they become.

The stays and visits are made up, in conftest.py, with a comment for what
should happen to each row. Every expected answer here is typed by hand.
"""
from __future__ import annotations

import pandas as pd
import pytest

from eventus.cleaners.merge_utils import (
    combine_rows,
    find_close_in_time,
    find_same_date,
    sort_by_start
)


def _merge_stays(stays, semantics, rules=None, gap=1, **options):
    """Run the three functions as the cleaner does."""
    stays  = sort_by_start(stays, semantics)
    merged = find_close_in_time(stays, semantics, gap)
    return combine_rows(stays, merged, semantics, rules or {}, **options)


def _merge_visits(visits, semantics, rules=None, **options):
    merged = find_same_date(visits, semantics)
    return combine_rows(visits, merged, semantics, rules or {}, **options)


def _into(merged) -> dict:
    """{row: (the row it goes into, why)}"""
    return {
        row: (into, reason)
        for row, into, reason in merged.itertuples(name=None)
    }


# ── Which stays go together ───────────────────────────────────────────────


@pytest.mark.parametrize(
    "gap, more",
    [
        # stay 4 starts the day after stay 3 ends
        (0, {}),
        (1, {4: (2, "adjacent")}),
        # stay 11 starts two days after stay 8 ends
        (2, {4: (2, "adjacent"), 11: (8, "adjacent")}),
    ],
)
def test_find_close_in_time(
    stays_to_merge, stays_to_merge_semantics, gap, more
):
    stays  = sort_by_start(stays_to_merge, stays_to_merge_semantics)
    merged = find_close_in_time(stays, stays_to_merge_semantics, gap)
    assert _into(merged) == {
        0: (2, "overlapping"),
        3: (2, "same_day"),
        9: (8, "overlapping"),
        # stay 9 is over by then, but stay 8 is not
        10: (8, "overlapping"),
        **more,
    }


def test_sort_by_start(stays_to_merge, stays_to_merge_semantics):
    stays = sort_by_start(stays_to_merge, stays_to_merge_semantics)
    assert stays.index.tolist() == [2, 0, 3, 4, 1, 5, 6, 8, 9, 10, 11, 7]


# ── What the stays become ─────────────────────────────────────────────────


def test_merged_stays(stays_to_merge, stays_to_merge_semantics):
    got = _merge_stays(
        stays_to_merge,
        stays_to_merge_semantics,
        {"dx": "unique", "bmi": "median"},
        keep_original_rows=True,
    )
    columns = [
        "person", "admit", "discharge", "hospital", "dx", "bmi",
        "original_rows",
    ]
    rows = {
        2: [1, "2022-01-01", "2022-01-12", "A", "asthma | copd | flu", 23,
            "2 | 0 | 3 | 4"],
        1: [1, "2022-03-01", "2022-03-02", "A", "asthma", 21, "1"],
        5: [1, "2022-01-02", "2022-01-04", "B", "flu", 30, "5"],
        6: [2, "2022-01-02", "2022-01-04", "A", "flu", 28, "6"],
        8: [2, "2022-01-10", "2022-01-30", "A", "asthma | copd | flu", 29,
            "8 | 9 | 10"],
        11: [2, "2022-02-01", "2022-02-02", "A", "copd", 33, "11"],
        7: [1, "2022-01-02", "2022-01-04", None, "flu", 25, "7"],
    }
    want = pd.DataFrame.from_dict(rows, orient="index", columns=columns)
    for col in ("admit", "discharge"):
        want[col] = pd.to_datetime(want[col])
    pd.testing.assert_frame_equal(got, want, check_dtype=False)


def test_stays_that_never_had_to_be_merged_stay_the_same(
    stays_to_merge, stays_to_merge_semantics
):
    alone = [1, 5, 6, 7, 11]
    got   = _merge_stays(
        stays_to_merge,
        stays_to_merge_semantics,
        {"dx": "unique", "bmi": "median"},
    )
    pd.testing.assert_frame_equal(
        got.loc[alone, stays_to_merge.columns],
        stays_to_merge.loc[alone],
        check_dtype=False,
    )


@pytest.mark.parametrize(
    "col, rule, expected",
    [
        # stays 2, 0, 3, 4, by start
        ("dx", "sequence", "asthma | flu | asthma | copd"),
        ("dx", "unique", "asthma | copd | flu"),
        # 20, 22, 24, 26
        ("bmi", "mean", 23),
        ("bmi", "median", 23),
        ("bmi", "min", 20),
        ("bmi", "max", 26),
        ("bmi", "variance", 5),
    ],
)
def test_each_rule(
    stays_to_merge, stays_to_merge_semantics, col, rule, expected
):
    got = _merge_stays(
        stays_to_merge, stays_to_merge_semantics, {col: rule}
    )
    assert got.loc[2, col] == expected


def test_without_a_rule_it_is_a_sequence(
    stays_to_merge, stays_to_merge_semantics
):
    got = _merge_stays(stays_to_merge, stays_to_merge_semantics)
    assert got.loc[2, "dx"] == "asthma | flu | asthma | copd"
    assert got.loc[2, "bmi"] == "20 | 22 | 24 | 26"
    # and the original rows are only there if asked for
    assert "original_rows" not in got.columns


# ── Visits ────────────────────────────────────────────────────────────────


def test_find_same_date(visits_to_merge, visits_to_merge_semantics):
    merged = find_same_date(visits_to_merge, visits_to_merge_semantics)
    assert _into(merged) == {1: (0, "same_date"), 7: (0, "same_date")}


def test_merged_visits(visits_to_merge, visits_to_merge_semantics):
    got = _merge_visits(
        visits_to_merge,
        visits_to_merge_semantics,
        {"triage": "sequence", "wait": "mean"},
        keep_original_rows=True,
    )
    columns = [
        "person", "visit_date", "hospital", "triage", "wait",
        "original_rows",
    ]
    rows = {
        0: [1, "2022-01-05", "A", "urgent | minor | urgent", 40,
            "0 | 1 | 7"],
        2: [1, "2022-01-06", "A", "minor", 10, "2"],
        3: [1, "2022-01-05", "B", "minor", 20, "3"],
        4: [2, "2022-01-05", "A", "minor", 25, "4"],
        5: [1, "2022-01-05", None, "minor", 35, "5"],
        6: [1, "2022-01-05", None, "minor", 45, "6"],
    }
    want = pd.DataFrame.from_dict(rows, orient="index", columns=columns)
    want["visit_date"] = pd.to_datetime(want["visit_date"])
    pd.testing.assert_frame_equal(got, want, check_dtype=False)


# ── Both ──────────────────────────────────────────────────────────────────


def test_the_data_given_is_not_changed(
    stays_to_merge,
    stays_to_merge_semantics,
    visits_to_merge,
    visits_to_merge_semantics,
):
    stays, visits = stays_to_merge.copy(), visits_to_merge.copy()
    _merge_stays(stays, stays_to_merge_semantics)
    _merge_visits(visits, visits_to_merge_semantics)
    pd.testing.assert_frame_equal(stays, stays_to_merge)
    pd.testing.assert_frame_equal(visits, visits_to_merge)


def test_rows_keep_their_index_after_earlier_ones_were_rejected(
    stays_to_merge, stays_to_merge_semantics
):
    left = stays_to_merge.loc[[3, 4, 11]]
    got  = _merge_stays(
        left, stays_to_merge_semantics, keep_original_rows=True
    )
    assert got["original_rows"].to_dict() == {3: "3 | 4", 11: "11"}


def test_no_rows(
    stays_to_merge,
    stays_to_merge_semantics,
    visits_to_merge,
    visits_to_merge_semantics,
):
    assert _merge_stays(
        stays_to_merge.iloc[:0], stays_to_merge_semantics
    ).empty
    assert _merge_visits(
        visits_to_merge.iloc[:0], visits_to_merge_semantics
    ).empty
