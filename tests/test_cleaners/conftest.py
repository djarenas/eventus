"""Shared fixtures: small made-up hospital stays and ED visits."""
from __future__ import annotations

import pandas as pd
import pytest

import eventus


@pytest.fixture
def stay_semantics():
    """Stays defined by hospital and unit, with one descriptor."""
    return eventus.EpisodeSemantics(
        identity="stay",
        entity_id_col="person_id",
        start_time_col="admit",
        end_time_col="discharge",
        also_defined_by=["hospital_id", "unit"],
        descriptor_cols={"dx": eventus.DescriptorColConfig(type="category")},
    )


@pytest.fixture
def visit_semantics():
    """ED visits defined by hospital and unit, with one descriptor."""
    return eventus.EventSemantics(
        identity="ed_visit",
        entity_id_col="person_id",
        date_col="visit_date",
        also_defined_by=["hospital_id", "unit"],
        descriptor_cols={"dx": eventus.DescriptorColConfig(type="category")},
    )


@pytest.fixture
def make_stays():
    """Build two overlapping stays for person 1 from (hospital, unit) pairs."""
    def _make(first, second):
        return pd.DataFrame(
            {
                "person_id": [1, 1],
                "admit": ["2022-01-01", "2022-01-04"],
                "discharge": ["2022-01-05", "2022-01-09"],
                "hospital_id": [first[0], second[0]],
                "unit": [first[1], second[1]],
                "dx": ["x", "y"],
            }
        )
    return _make


@pytest.fixture
def make_visits():
    """Build two same-day visits for person 1 from (hospital, unit) pairs."""
    def _make(first, second):
        return pd.DataFrame(
            {
                "person_id": [1, 1],
                "visit_date": ["2022-01-01", "2022-01-01"],
                "hospital_id": [first[0], second[0]],
                "unit": [first[1], second[1]],
                "dx": ["x", "y"],
            }
        )
    return _make


@pytest.fixture
def good_stays():
    """Five stays of three people, with the columns of stay_semantics."""
    return pd.DataFrame(
        {
            "person_id": [1, 1, 2, 3, 3],
            "admit": pd.to_datetime(
                ["2022-01-01", "2022-01-05", "2022-02-01",
                 "2022-03-01", "2022-03-04"]
            ),
            "discharge": pd.to_datetime(
                ["2022-01-05", "2022-01-09", "2022-02-03",
                 "2022-03-06", "2022-03-09"]
            ),
            "hospital_id": ["A", "A", "A", "B", "B"],
            "unit": ["icu", "icu", "ward", "icu", "icu"],
            "dx": ["I21", "I50", "J18", "E11", "E10"],
        }
    )
