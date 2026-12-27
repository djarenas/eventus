"""
Good data for the reports. Each test breaks its own copy.

The three steps connect: a rejection, then a merge, then a change.
"""
from __future__ import annotations

import pytest

import eventus


@pytest.fixture
def good_rejection():
    """5 of 100 rows rejected. Two of them have both dates missing."""
    return {
        "name": "start_and_end",
        "rows_in": 100,
        "rows_out": 95,
        "entities_in": 20,
        "entities_out": 19,
        "reasons": {"null_start_date": 3, "null_end_date": 4},
    }


@pytest.fixture
def good_merge():
    """15 of 95 rows merged into others."""
    return {
        "name": "merge",
        "rows_in": 95,
        "rows_out": 80,
        "entities_in": 19,
        "entities_out": 19,
        "settings": {"meaningful_gap_days": 1},
    }


@pytest.fixture
def good_change():
    """7 of 80 rows changed."""
    return {
        "name": "causality",
        "rows_in": 80,
        "rows_out": 80,
        "entities_in": 19,
        "entities_out": 19,
        "rows_changed": 7,
        "reasons": {"end_before_start_swapped": 7},
        "settings": {"causality_check": "swap"},
    }


@pytest.fixture
def episode_semantics():
    return eventus.EpisodeSemantics(
        identity="hospital_stay",
        entity_id_col="patient_id",
        entity_name="patients",
        start_time_col="admit_date",
        end_time_col="discharge_date",
    )


@pytest.fixture
def event_semantics():
    return eventus.EventSemantics(
        identity="ed_visit",
        entity_id_col="patient_id",
        entity_name="patients",
        date_col="visit_date",
    )
