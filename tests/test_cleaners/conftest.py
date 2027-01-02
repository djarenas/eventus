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


@pytest.fixture
def stays_to_merge():
    """
    Made-up stays, out of order on purpose. The comments say what should
    happen to each one if the longest gap is 1 day.
    """
    columns = ["person", "hospital", "admit", "discharge", "dx", "bmi"]
    rows = [
        # person 1, hospital A: 2, 0, 3, and 4 are one long stay
        [1, "A", "2022-01-03", "2022-01-08", "flu", 22],      # 0: into 2
        [1, "A", "2022-03-01", "2022-03-02", "asthma", 21],   # 1: alone
        [1, "A", "2022-01-01", "2022-01-05", "asthma", 20],   # 2: the first
        [1, "A", "2022-01-08", "2022-01-10", "asthma", 24],   # 3: into 2
        [1, "A", "2022-01-11", "2022-01-12", "copd", 26],     # 4: into 2
        # same days as stay 2, but not the same hospital, person, or known
        [1, "B", "2022-01-02", "2022-01-04", "flu", 30],      # 5: alone
        [2, "A", "2022-01-02", "2022-01-04", "flu", 28],      # 6: alone
        [1, None, "2022-01-02", "2022-01-04", "flu", 25],     # 7: alone
        # person 2: 9 and 10 are both inside 8, but do not touch each other
        [2, "A", "2022-01-10", "2022-01-30", "copd", 27],     # 8: the first
        [2, "A", "2022-01-12", "2022-01-13", "flu", 29],      # 9: into 8
        [2, "A", "2022-01-20", "2022-01-21", "asthma", 31],   # 10: into 8
        [2, "A", "2022-02-01", "2022-02-02", "copd", 33],     # 11: alone
    ]
    stays = pd.DataFrame(rows, columns=columns)
    for col in ("admit", "discharge"):
        stays[col] = pd.to_datetime(stays[col])
    return stays


@pytest.fixture
def stays_to_merge_semantics():
    """What the columns of stays_to_merge mean."""
    return eventus.EpisodeSemantics(
        identity="stay",
        entity_id_col="person",
        start_time_col="admit",
        end_time_col="discharge",
        also_defined_by=["hospital"],
        descriptor_cols={
            "dx": eventus.DescriptorColConfig(type="category"),
            "bmi": eventus.DescriptorColConfig(type="numeric"),
        },
    )


@pytest.fixture
def visits_to_merge():
    """Made-up ED visits. The comments say what should happen to each one."""
    columns = ["person", "hospital", "visit_date", "triage", "wait"]
    rows = [
        [1, "A", "2022-01-05", "urgent", 30],   # 0: the first
        [1, "A", "2022-01-05", "minor", 50],    # 1: into 0
        [1, "A", "2022-01-06", "minor", 10],    # 2: alone, another date
        [1, "B", "2022-01-05", "minor", 20],    # 3: alone, another hospital
        [2, "A", "2022-01-05", "minor", 25],    # 4: alone, another person
        [1, None, "2022-01-05", "minor", 35],   # 5: alone, hospital unknown
        [1, None, "2022-01-05", "minor", 45],   # 6: alone, hospital unknown
        [1, "A", "2022-01-05", "urgent", 40],   # 7: into 0
    ]
    visits = pd.DataFrame(rows, columns=columns)
    visits["visit_date"] = pd.to_datetime(visits["visit_date"])
    return visits


@pytest.fixture
def visits_to_merge_semantics():
    """What the columns of visits_to_merge mean."""
    return eventus.EventSemantics(
        identity="ed_visit",
        entity_id_col="person",
        date_col="visit_date",
        also_defined_by=["hospital"],
        descriptor_cols={
            "triage": eventus.DescriptorColConfig(type="category"),
            "wait": eventus.DescriptorColConfig(type="numeric"),
        },
    )


@pytest.fixture
def stays_to_clean():
    """
    Made-up raw stays. The comments say what should happen to each one
    with the default config.
    """
    columns = ["person", "admit", "discharge", "dx"]
    rows = [
        [1, "2022-01-01", "2022-01-05", "flu"],         # 0: kept
        [1, "2022-01-01", "2022-01-05", "flu"],         # 1: repeats 0
        [1, "2022-01-06", "2022-01-08", "copd"],        # 2: kept
        [None, "2022-01-01", "2022-01-02", "flu"],      # 3: nobody's
        [2, "hello", "2022-01-05", "flu"],              # 4: unreadable
        [2, None, "", "flu"],                           # 5: no dates, one is ""
        [2, "2022-02-01", None, "flu"],                 # 6: no end
        [2, "2022-03-09", "2022-03-01", "flu"],         # 7: backwards
        [3, "1800-01-01", "2022-01-01", "flu"],         # 8: too early
        [3, "2022-01-01", "2200-01-01", "flu"],         # 9: too late
        [3, "2022-05-01 10:45", "2022-05-02", "flu"],   # 10: kept, rounded
    ]
    return pd.DataFrame(rows, columns=columns)


@pytest.fixture
def stays_to_clean_semantics():
    """What the columns of stays_to_clean mean."""
    return eventus.EpisodeSemantics(
        identity="stay",
        entity_id_col="person",
        start_time_col="admit",
        end_time_col="discharge",
        descriptor_cols={"dx": eventus.DescriptorColConfig(type="category")},
    )


@pytest.fixture
def visits_to_clean():
    """
    Made-up raw ED visits. The comments say what should happen to each one
    with the default config.
    """
    columns = ["person", "visit_date", "triage"]
    rows = [
        [1, "2022-01-05", "urgent"],         # 0: kept
        [1, "2022-01-05", "urgent"],         # 1: repeats 0
        [1, "2022-01-05", "minor"],          # 2: kept, not the same triage
        [None, "2022-01-05", "minor"],       # 3: nobody's
        [2, "01/05/2022", "minor"],          # 4: unreadable
        [2, None, "minor"],                  # 5: no date
        [2, "1800-01-01", "minor"],          # 6: too early
        [2, "2200-01-01", "minor"],          # 7: too late
        [2, "2022-01-07 23:59", "minor"],    # 8: kept, rounded
    ]
    return pd.DataFrame(rows, columns=columns)


@pytest.fixture
def visits_to_clean_semantics():
    """What the columns of visits_to_clean mean."""
    return eventus.EventSemantics(
        identity="ed_visit",
        entity_id_col="person",
        date_col="visit_date",
        descriptor_cols={
            "triage": eventus.DescriptorColConfig(type="category")
        },
    )
