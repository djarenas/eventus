"""
merge_utils: which rows go together, and what they become.

The stays and visits are made up, in conftest.py, with a comment for what
should happen to each row. Every expected answer here is typed by hand.
"""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pytest

import eventus.contracts as contracts
from eventus import DescriptorColConfig, EpisodeSemantics
from eventus.cleaners.merge_utils import (
    combine_rows,
    count_incomplete,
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
    ],
)
def test_each_rule(
    stays_to_merge, stays_to_merge_semantics, col, rule, expected
):
    got = _merge_stays(
        stays_to_merge, stays_to_merge_semantics, {col: rule}
    )
    assert got.loc[2, col] == expected


@pytest.mark.parametrize(
    "rule, joined",
    [
        ("sequence", "asthma | MISSING | asthma | copd"),
        ("unique", "asthma | copd | MISSING"),
    ],
)
def test_a_missing_value_in_joined_text(
    stays_to_merge, stays_to_merge_semantics, rule, joined
):
    # one of the four in 2, all three in 8, and one that is alone
    stays_to_merge.loc[[0, 5, 8, 9, 10], "dx"] = None
    got = _merge_stays(
        stays_to_merge, stays_to_merge_semantics, {"dx": rule}
    )
    assert got["dx"].dropna().to_dict() == {
        2: joined, 1: "asthma", 6: "flu", 11: "copd", 7: "flu"
    }


def test_every_rule_in_the_contract_can_be_done(
    stays_to_merge, stays_to_merge_semantics
):
    """
    A rule needs its code in merge_utils.py. If you add one to contracts.py,
    add it here too, with its answer.
    """
    expected = {
        # stays 8, 9, and 10
        "dx": {
            "sequence": "copd | flu | asthma",
            "unique": "asthma | copd | flu",
        },
        # with 27, 29, and 34
        "bmi": {"mean": 30, "median": 29, "min": 27, "max": 34},
    }
    assert set(expected["dx"]) == set(contracts.CATEGORY_MERGING_RULES)
    assert set(expected["bmi"]) == set(contracts.NUMERIC_MERGING_RULES)
    stays_to_merge.loc[10, "bmi"] = 34
    for col, answers in expected.items():
        for rule, answer in answers.items():
            got = _merge_stays(
                stays_to_merge, stays_to_merge_semantics, {col: rule}
            )
            assert got.loc[8, col] == answer, rule


def test_without_a_rule_it_is_a_sequence(
    stays_to_merge, stays_to_merge_semantics
):
    got = _merge_stays(stays_to_merge, stays_to_merge_semantics)
    assert got.loc[2, "dx"] == "asthma | flu | asthma | copd"
    assert got.loc[2, "bmi"] == "20 | 22 | 24 | 26"
    # and the original rows are only there if asked for
    assert "original_rows" not in got.columns


def test_ids_and_types_are_joined(stays_to_merge, stays_to_merge_semantics):
    stays = stays_to_merge.assign(
        stay_id=[f"S{row}" for row in stays_to_merge.index],
        kind=["ward", "ward", "ICU", "ICU", None, "ICU"] + [None] * 6,
    )
    semantics = replace(
        stays_to_merge_semantics,
        episode_id_col="stay_id",
        episode_type_col="kind",
    )
    got = _merge_stays(stays, semantics)
    assert got["stay_id"].to_dict() == {
        2: "S2 | S0 | S3 | S4",
        1: "S1",
        5: "S5",
        6: "S6",
        8: "S8 | S9 | S10",
        11: "S11",
        7: "S7",
    }
    # each type once, and blank if none of them has one
    assert got["kind"].dropna().to_dict() == {
        2: "ICU | ward | MISSING", 1: "ward", 5: "ICU"
    }


# ── When some values are missing ──────────────────────────────────────────

MISSING = None


@pytest.fixture
def merged_numbers_table():
    """
    The BMI of stays that are merged into one. Incomplete means that some
    were missing, but not all: the report has to say it.
    """
    return [
        # raw bmi              rule         merged bmi   incomplete
        [[20, 30],             "median",    25,          False],
        [[20, MISSING, 30],    "median",    25,          True],
        [[20, MISSING, 30],    "mean",      25,          True],
        [[20, MISSING, 30],    "min",       20,          True],
        [[20, MISSING, 30],    "max",       30,          True],
        [[20, MISSING],        "median",    20,          True],
        [[MISSING, MISSING],   "median",    MISSING,     False],
        # a stay that is alone was not merged, so nothing was left out
        [[20],                 "median",    20,          False],
        [[MISSING],            "median",    MISSING,     False],
    ]


@pytest.fixture
def merged_text_table():
    """The diagnosis of stays that are merged into one."""
    return [
        # raw dx                  rule         merged dx               incompl.
        [["flu", "copd"],         "sequence",  "flu | copd",           False],
        [["flu", MISSING, "flu"], "sequence",  "flu | MISSING | flu",  True],
        [["flu", MISSING, "flu"], "unique",    "flu | MISSING",        True],
        [[MISSING, "flu"],        "unique",    "flu | MISSING",        True],
        [[MISSING, MISSING],      "unique",    MISSING,                False],
        [[MISSING],               "unique",    MISSING,                False],
    ]


def _merge_one(values, col_type, rule):
    """Merge stays with these values, and count what is incomplete."""
    stays = pd.DataFrame(
        {
            "person": 1,
            "admit": pd.Timestamp("2022-01-01"),
            "discharge": pd.Timestamp("2022-01-05"),
            "value": pd.Series(
                values, dtype=float if col_type == "numeric" else object
            ),
        }
    )
    semantics = EpisodeSemantics(
        entity_id_col="person",
        start_time_col="admit",
        end_time_col="discharge",
        descriptor_cols={"value": DescriptorColConfig(type=col_type)},
    )
    merged   = find_close_in_time(stays, semantics, 0)
    combined = combine_rows(stays, merged, semantics, {"value": rule})
    assert len(combined) == 1
    value = combined["value"].iloc[0]
    return (
        MISSING if pd.isna(value) else value,
        count_incomplete(stays, merged, semantics),
    )


@pytest.mark.parametrize(
    "table, col_type",
    [("merged_numbers_table", "numeric"), ("merged_text_table", "category")],
)
def test_merging_with_missing_values(table, col_type, request):
    table = request.getfixturevalue(table)
    got   = []
    for values, rule, *_ in table:
        value, incomplete = _merge_one(values, col_type, rule)
        assert incomplete in ({}, {"value": 1})
        got.append([values, rule, value, bool(incomplete)])
    assert got == table


@pytest.mark.parametrize("rule", ["mean", "median", "min", "max"])
def test_a_stay_that_is_alone_keeps_its_number(rule):
    """Every rule gives back a BMI, so the column has only one meaning."""
    assert _merge_one([25], "numeric", rule) == (25, {})


def test_count_incomplete(stays_to_merge, stays_to_merge_semantics):
    stays = stays_to_merge.assign(stay_id=None)
    # one of the four stays in 2, and one of the three in 8
    stays.loc[[3, 9], "bmi"] = None
    # all of those in 8, and two that are alone
    stays.loc[[1, 5, 8, 9, 10], "dx"] = None
    stays.loc[[0, 2], "stay_id"]      = ["S0", "S2"]
    semantics = replace(stays_to_merge_semantics, episode_id_col="stay_id")
    stays  = sort_by_start(stays, semantics)
    merged = find_close_in_time(stays, semantics, 1)
    assert count_incomplete(stays, merged, semantics) == {
        "bmi": 2, "stay_id": 1
    }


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


def test_visit_ids_are_joined(visits_to_merge, visits_to_merge_semantics):
    visits = visits_to_merge.assign(visit_id=list("abcdefgh"))
    got    = _merge_visits(
        visits, replace(visits_to_merge_semantics, event_id_col="visit_id")
    )
    assert got["visit_id"].to_dict() == {
        0: "a | b | h", 2: "c", 3: "d", 4: "e", 5: "f", 6: "g"
    }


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
