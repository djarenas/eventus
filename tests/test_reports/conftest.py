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
        "name": "missing_dates",
        "n_rows_in": 100,
        "n_rows_out": 95,
        "n_entities_in": 20,
        "n_entities_out": 19,
        "reasons": {"null_start_date": 3, "null_end_date": 4},
    }


@pytest.fixture
def good_filter():
    """15 of 95 rows left out, and 2 of 19 entities with them."""
    return {
        "name": "keep_dates",
        "n_rows_in": 95,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 17,
        "reasons": {"before": 9, "after": 6},
        "settings": {"start": "2022-01-01", "end": "2022-12-31"},
    }


@pytest.fixture
def good_merge():
    """15 of 95 rows merged into others."""
    return {
        "name": "close_in_time",
        "n_rows_in": 95,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "reasons": {"overlapping": 9, "same_day": 6},
        "reasons_by_column": {
            "hospital_id": {
                "A": {"overlapping": 9, "same_day": 2},
                "B": {"same_day": 4},
            },
        },
        "settings": {"meaningful_gap_days": 1},
    }


@pytest.fixture
def good_change():
    """7 of 80 rows changed."""
    return {
        "name": "causality",
        "n_rows_in": 80,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "n_rows_changed": 7,
        "reasons": {"end_before_start_swapped": 7},
        "settings": {"causality_errors": "swap"},
    }


@pytest.fixture
def good_drop_columns():
    """2 columns dropped. All 95 rows are still there."""
    return {
        "name": "columns_not_in_semantics",
        "n_rows_in": 95,
        "n_rows_out": 95,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "columns_dropped": ["insurer", "notes"],
        "settings": {"drop_columns_not_in_semantics": True},
    }


@pytest.fixture
def good_events_merge():
    """The same 15 rows as good_merge, for events."""
    return {
        "name": "same_date",
        "n_rows_in": 95,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "reasons": {"same_date": 15},
    }


@pytest.fixture
def good_periods_merge():
    """The same 15 rows as good_merge, for analysis periods."""
    return {
        "name": "one_period_per_entity",
        "n_rows_in": 95,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "reasons": {"first_start_to_last_end": 15},
        "settings": {"several_periods": "first_to_last"},
    }


@pytest.fixture
def good_events_change():
    """The same 7 rows as good_change, for events."""
    return {
        "name": "finer_than_resolution",
        "n_rows_in": 80,
        "n_rows_out": 80,
        "n_entities_in": 19,
        "n_entities_out": 19,
        "n_rows_changed": 7,
        "reasons": {"rounded_down": 7},
        "settings": {"time_resolution": "day"},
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


@pytest.fixture
def analysis_period_semantics():
    return eventus.AnalysisPeriodSemantics(
        identity="medicaid_2022",
        entity_id_col="patient_id",
        entity_name="patients",
        start_time_col="enrolled",
        end_time_col="left",
    )
