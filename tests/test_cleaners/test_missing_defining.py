"""A row with a blank defining column is kept and never merged."""
from __future__ import annotations

import pandas as pd
import pytest

import eventus
from eventus.cleaners.event_consolidate_config import EventConsolidateConfig
from eventus.cleaners.merge_config import MergeConfig

# (hospital, unit) of each row; at least one value is blank in every pair
BLANK_PAIRS = [
    pytest.param(("A", "icu"), (None, "icu"), id="known-vs-blank"),
    pytest.param((None, "icu"), (None, "icu"), id="same-column-blank"),
    pytest.param((None, "icu"), ("A", None), id="different-columns-blank"),
    pytest.param((None, None), (None, None), id="all-blank"),
]


def _clean_stays(raw, semantics):
    config = eventus.EpisodesCleanerConfig(
        merge=MergeConfig(meaningful_gap_days=1)
    )
    cleaner = eventus.EpisodesCleaner(raw, semantics, config)
    return cleaner, cleaner.clean().data


def _clean_visits(raw, semantics):
    config = eventus.EventsCleanerConfig(consolidate=EventConsolidateConfig())
    cleaner = eventus.EventsCleaner(raw, semantics, config)
    return cleaner, cleaner.clean().data


def _assert_rows_unchanged(got, raw):
    """Defining columns and descriptors come out as they went in."""
    cols = ["hospital_id", "unit", "dx"]
    got = got.sort_values("dx")[cols].astype(object)
    want = raw.sort_values("dx")[cols].astype(object)
    assert got.where(got.notna(), None).values.tolist() == (
        want.where(want.notna(), None).values.tolist()
    )


@pytest.mark.parametrize("first, second", BLANK_PAIRS)
def test_blank_stays_are_kept_apart(first, second, make_stays, stay_semantics):
    raw = make_stays(first, second)
    cleaner, got = _clean_stays(raw, stay_semantics)
    _assert_rows_unchanged(got, raw)
    got = got.sort_values("dx")
    assert got["admit"].tolist() == [
        pd.Timestamp("2022-01-01"), pd.Timestamp("2022-01-04")
    ]
    assert got["discharge"].tolist() == [
        pd.Timestamp("2022-01-05"), pd.Timestamp("2022-01-09")
    ]
    assert cleaner.rejected.empty


@pytest.mark.parametrize("first, second", BLANK_PAIRS)
def test_blank_visits_are_kept_apart(
    first, second, make_visits, visit_semantics
):
    raw = make_visits(first, second)
    cleaner, got = _clean_visits(raw, visit_semantics)
    _assert_rows_unchanged(got, raw)
    assert cleaner.rejected.empty


def test_stays_without_blanks_still_merge(make_stays, stay_semantics):
    _, got = _clean_stays(
        make_stays(("A", "icu"), ("A", "icu")), stay_semantics
    )
    assert len(got) == 1
    assert got["admit"].iloc[0] == pd.Timestamp("2022-01-01")
    assert got["discharge"].iloc[0] == pd.Timestamp("2022-01-09")
    assert got["dx"].iloc[0] == "x | y"


def test_visits_without_blanks_still_consolidate(make_visits, visit_semantics):
    _, got = _clean_visits(
        make_visits(("A", "icu"), ("A", "icu")), visit_semantics
    )
    assert len(got) == 1
    assert got["dx"].iloc[0] == "x | y"


def test_blank_stay_between_two_that_merge(make_stays, stay_semantics):
    """A blank row does not stop its neighbors from merging."""
    raw = make_stays(("A", "icu"), ("A", "icu"))
    blank = raw.iloc[[0]].assign(
        admit="2022-01-02", hospital_id=None, dx="z"
    )
    raw = pd.concat([raw.iloc[[0]], blank, raw.iloc[[1]]], ignore_index=True)
    _, got = _clean_stays(raw, stay_semantics)
    assert sorted(got["dx"]) == ["x | y", "z"]
