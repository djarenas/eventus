"""Good data for the data objects. Each test breaks its own copy."""
from __future__ import annotations

import pandas as pd
import pytest

from eventus import (
    AnalysisPeriodSemantics,
    DescriptorColConfig,
    Episodes,
    EpisodeSemantics,
    Events,
    EventSemantics,
)
from eventus.data_objects.analysis_periods import AnalysisPeriods


@pytest.fixture
def good_stays():
    """Three clean hospital stays, for two patients."""
    return pd.DataFrame(
        {
            "patient_id": [1, 1, 2],
            "admit_date": ["2022-01-01", "2022-03-01", "2022-05-01"],
            "discharge_date": ["2022-01-05", "2022-03-09", "2022-05-02"],
            "hospital_id": ["A", "B", "A"],
            "diagnosis": ["asthma", "flu", "asthma"],
            "stay_id": [101, 102, 103],
            "stay_type": ["urgent", "planned", "urgent"],
        }
    )


@pytest.fixture
def good_visits():
    """Three clean visits, for two patients."""
    return pd.DataFrame(
        {
            "patient_id": [1, 1, 2],
            "visit_date": ["2022-01-01", "2022-03-01", "2022-05-01"],
            "hospital_id": ["A", "B", "A"],
            "diagnosis": ["asthma", "flu", "asthma"],
            "visit_id": [201, 202, 203],
        }
    )


@pytest.fixture
def good_periods():
    """Clean analysis periods for three patients, each with its own dates."""
    return pd.DataFrame(
        {
            "patient_id": [1, 2, 3],
            "analysis_start": ["2022-01-01", "2022-02-01", "2022-03-01"],
            "analysis_end": ["2022-12-31", "2022-06-30", "2022-03-11"],
        }
    )


@pytest.fixture
def stay_semantics():
    return EpisodeSemantics(
        identity="stay",
        entity_id_col="patient_id",
        start_time_col="admit_date",
        end_time_col="discharge_date",
        also_defined_by=["hospital_id"],
        descriptor_cols={"diagnosis": DescriptorColConfig(type="category")},
        episode_id_col="stay_id",
        episode_type_col="stay_type",
    )


@pytest.fixture
def visit_semantics():
    return EventSemantics(
        identity="visit",
        entity_id_col="patient_id",
        date_col="visit_date",
        also_defined_by=["hospital_id"],
        descriptor_cols={"diagnosis": DescriptorColConfig(type="category")},
        event_id_col="visit_id",
    )


@pytest.fixture
def period_semantics():
    return AnalysisPeriodSemantics(
        identity="medicaid_2022",
        entity_id_col="patient_id",
        start_time_col="analysis_start",
        end_time_col="analysis_end",
    )


@pytest.fixture
def good(
    good_stays,
    stay_semantics,
    good_visits,
    visit_semantics,
    good_periods,
    period_semantics,
):
    """For each class, by name: the class, its data, and its semantics."""
    return {
        "Episodes": (Episodes, good_stays, stay_semantics),
        "Events": (Events, good_visits, visit_semantics),
        "AnalysisPeriods": (AnalysisPeriods, good_periods, period_semantics),
    }
