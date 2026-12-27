"""
What DatedRecords does for its children, tested on the real ones.

The dates and the columns of each child are in test_episodes_and_events
and test_analysis_periods.
"""
from __future__ import annotations

import pandas as pd
import pytest

from eventus.data_objects.dated_records_base import DatedRecords
from eventus.data_objects.intervals import Intervals

each_child = pytest.mark.parametrize(
    "child", ["Episodes", "Events", "AnalysisPeriods"]
)

# Every class on the way from each child to DatedRecords
START = {
    "Episodes": "[Episodes] Error: [Intervals] Error: [DatedRecords] Error: ",
    "Events": "[Events] Error: [DatedRecords] Error: ",
    "AnalysisPeriods": (
        "[AnalysisPeriods] Error: [Intervals] Error: [DatedRecords] Error: "
    ),
}


def test_the_parent_cannot_be_created(good_visits, visit_semantics):
    with pytest.raises(TypeError, match="DatedRecords"):
        DatedRecords(good_visits, visit_semantics)


def test_intervals_cannot_be_created(good_stays, stay_semantics):
    with pytest.raises(TypeError, match="Intervals"):
        Intervals(good_stays, stay_semantics)


@pytest.mark.parametrize(
    "child, has_start_and_end",
    [("Episodes", True), ("Events", False), ("AnalysisPeriods", True)],
)
def test_only_some_are_intervals(good, child, has_start_and_end):
    cls, data, semantics = good[child]
    records = cls(data, semantics)
    assert isinstance(records, Intervals) == has_start_and_end


@pytest.mark.parametrize(
    "child, patients",
    [
        ("Episodes", [1, 1, 2]),
        ("Events", [1, 1, 2]),
        ("AnalysisPeriods", [1, 2, 3]),
    ],
)
def test_good_data_is_kept(good, child, patients):
    cls, data, semantics = good[child]
    records = cls(data, semantics)
    assert isinstance(records, DatedRecords)
    assert records.semantics is semantics
    assert list(records.data.columns) == list(data.columns)
    assert list(records.data["patient_id"]) == patients
    assert len(records) == 3


@pytest.mark.parametrize("child", ["Episodes", "Events"])
def test_defining_and_descriptor_columns_are_kept(good, child):
    cls, data, semantics = good[child]
    records = cls(data, semantics)
    assert list(records.data["hospital_id"]) == ["A", "B", "A"]
    assert list(records.data["diagnosis"]) == ["asthma", "flu", "asthma"]


# ── Checks ────────────────────────────────────────────────────────────────


@each_child
@pytest.mark.parametrize("not_data", [None, [1, 2], {"patient_id": [1]}])
def test_data_must_be_a_dataframe(good, child, not_data):
    cls, _, semantics = good[child]
    with pytest.raises(TypeError) as error:
        cls(not_data, semantics)
    message = str(error.value)
    assert message.startswith(START[child])
    assert "data must be a pandas DataFrame" in message


@each_child
@pytest.mark.parametrize("not_semantics", [None, "patient_id", {}])
def test_semantics_must_be_semantics(good, child, not_semantics):
    cls, data, _ = good[child]
    with pytest.raises(TypeError) as error:
        cls(data, not_semantics)
    message = str(error.value)
    assert message.startswith(START[child])
    assert "semantics must be of type Semantics" in message


@pytest.mark.parametrize(
    "child, column",
    [
        ("Episodes", "patient_id"),
        ("Episodes", "hospital_id"),
        ("Episodes", "diagnosis"),
        ("Events", "patient_id"),
        ("Events", "hospital_id"),
        ("Events", "diagnosis"),
        ("AnalysisPeriods", "patient_id"),
    ],
)
def test_a_shared_column_is_missing(good, child, column):
    cls, data, semantics = good[child]
    with pytest.raises(ValueError) as error:
        cls(data.drop(columns=column), semantics)
    message = str(error.value)
    assert message.startswith(START[child])
    assert f"missing required columns: ['{column}']" in message


# ── Its own copy ──────────────────────────────────────────────────────────


@each_child
def test_the_original_data_is_not_changed(good, child):
    cls, data, semantics = good[child]
    before = data.copy()
    cls(data, semantics)
    pd.testing.assert_frame_equal(data, before)


@each_child
def test_later_changes_to_the_original_do_not_reach_it(good, child):
    cls, data, semantics = good[child]
    records = cls(data, semantics)
    data.loc[0, "patient_id"] = 99
    assert records.data.loc[0, "patient_id"] == 1


@each_child
def test_the_index_is_reset(good, child):
    cls, data, semantics = good[child]
    data.index = [7, 7, 3]
    assert list(cls(data, semantics).data.index) == [0, 1, 2]


@each_child
def test_copy(good, child):
    cls, data, semantics = good[child]
    records = cls(data, semantics)
    copied = records.copy()
    assert type(copied) is cls
    assert copied.semantics is semantics
    pd.testing.assert_frame_equal(copied.data, records.data)

    copied.data.loc[0, "patient_id"] = 99
    assert records.data.loc[0, "patient_id"] == 1
