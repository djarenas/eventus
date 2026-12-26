"""Good data for the reports. Each test breaks its own copy."""
from __future__ import annotations

import pytest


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
