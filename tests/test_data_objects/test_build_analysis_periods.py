"""
The four ways to build AnalysisPeriods from something else.

Every expected date was worked out by hand.
"""
from __future__ import annotations

import dataclasses

import pandas as pd
import pytest

from eventus import AnalysisPeriods, Episodes, Events, EventSemantics


def _dates(periods):
    """The start and end of each entity, as text."""
    data = periods.data
    return {
        entity: (str(start.date()), str(end.date()))
        for entity, start, end in zip(
            data["patient_id"], data["analysis_start"], data["analysis_end"]
        )
    }


def _events(patients, dates, identity="failure"):
    return Events(
        pd.DataFrame({"patient_id": patients, "date": dates}),
        EventSemantics(
            identity=identity, entity_id_col="patient_id", date_col="date"
        ),
    )


def _ages(births, age_start, age_end, **options):
    """Analysis periods of patients 1, 2, ..., from their births."""
    people = pd.DataFrame(
        {"patient_id": range(1, len(births) + 1), "birth_date": births}
    )
    return AnalysisPeriods.construct_from_age_window(
        people, "birth_date", age_start, age_end, "patient_id", **options
    )


# ── From a calendar ───────────────────────────────────────────────────────


def test_calendar(recwarn):
    periods = AnalysisPeriods.construct_from_calendar(
        entity_ids=[1, 2],
        start="2022-01-01",
        end="2022-12-31",
        entity_col="patient_id",
        identity="medicaid_2022",
        description="Years with coverage",
    )
    assert _dates(periods) == {
        1: ("2022-01-01", "2022-12-31"),
        2: ("2022-01-01", "2022-12-31"),
    }
    assert periods.identity == "medicaid_2022"
    assert periods.description == "Years with coverage"
    assert periods.how_built == "2022-01-01 to 2022-12-31, same for everyone"
    assert len(recwarn) == 0


@pytest.mark.parametrize(
    "start, end, kind, words",
    [
        ("01/02/2022", "2022-12-31", ValueError, "'start' has 1 date(s) not"),
        ("2022-01-01", "soon", ValueError, "'end' has 1 date(s) not"),
        (20220101, "2022-12-31", TypeError, "'start' must have dates"),
        ("2022-01-01", None, ValueError, "'end' is missing"),
        ("2022-12-31", "2022-01-01", ValueError, "must not be after end"),
    ],
)
def test_calendar_with_a_bad_date(start, end, kind, words):
    with pytest.raises(kind) as error:
        AnalysisPeriods.construct_from_calendar([1], start, end, "patient_id")
    message = str(error.value)
    assert message.startswith("[AnalysisPeriods] Error: ")
    assert words in message


def test_calendar_with_a_repeated_entity():
    with pytest.raises(ValueError, match=r"Duplicate entities found: \[2\]"):
        AnalysisPeriods.construct_from_calendar(
            [1, 2, 2], "2022-01-01", "2022-12-31", "patient_id"
        )


# ── From events ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "offset_start, offset_end, unit, dates, words",
    [
        (-365, 365, "days", ("2021-06-15", "2023-06-15"),
         "365 days before to 365 days after 'failure'"),
        (30, 90, "days", ("2022-07-15", "2022-09-13"),
         "30 to 90 days after 'failure'"),
        (-90, -30, "days", ("2022-03-17", "2022-05-16"),
         "90 to 30 days before 'failure'"),
        (0, 0, "days", ("2022-06-15", "2022-06-15"),
         "0 to 0 days after 'failure'"),
        (-1, 2, "months", ("2022-05-15", "2022-08-15"),
         "1 months before to 2 months after 'failure'"),
        (-2, 1, "years", ("2020-06-15", "2023-06-15"),
         "2 years before to 1 years after 'failure'"),
    ],
)
def test_events(offset_start, offset_end, unit, dates, words, recwarn):
    periods = AnalysisPeriods.construct_from_events(
        _events([1], ["2022-06-15"]), offset_start, offset_end, unit
    )
    assert _dates(periods) == {1: dates}
    assert periods.how_built == words
    assert len(recwarn) == 0


def test_events_keep_the_dates_of_each_entity():
    periods = AnalysisPeriods.construct_from_events(
        _events([7, 3], ["2022-01-10", "2020-01-20"]),
        offset_start=0,
        offset_end=10,
        identity="after_failure",
        description="Warranty",
    )
    assert _dates(periods) == {
        7: ("2022-01-10", "2022-01-20"),
        3: ("2020-01-20", "2020-01-30"),
    }
    assert periods.identity == "after_failure"
    assert periods.description == "Warranty"


def test_events_without_a_name():
    periods = AnalysisPeriods.construct_from_events(
        _events([1], ["2022-06-15"], identity=None), 0, 30
    )
    assert periods.how_built == "0 to 30 days after the event"


def test_events_need_one_event_per_entity(good_visits, visit_semantics):
    # patient 1 has two visits
    visits = Events(good_visits, visit_semantics)
    with pytest.raises(ValueError) as error:
        AnalysisPeriods.construct_from_events(visits, 0, 30)
    message = str(error.value)
    assert message.startswith(
        "[AnalysisPeriods] Error: each entity must have only one event"
    )
    assert "Duplicate entities found: [1]" in message


def test_events_must_be_events(good_visits):
    with pytest.raises(TypeError, match="needs an Events object, got DataF"):
        AnalysisPeriods.construct_from_events(good_visits, 0, 30)


@pytest.mark.parametrize(
    "offset_start, offset_end, unit, kind, words",
    [
        (5, 1, "days", ValueError, "offset_start (5) must not be after"),
        (1.5, 3, "days", TypeError, "offset_start must be a whole number"),
        (1, "3", "days", TypeError, "offset_end must be a whole number"),
        (True, 3, "days", TypeError, "offset_start must be a whole number"),
        (1, 2, "weeks", ValueError, "unit must be one of ['days', 'months'"),
    ],
)
def test_events_with_bad_offsets(offset_start, offset_end, unit, kind, words):
    with pytest.raises(kind) as error:
        AnalysisPeriods.construct_from_events(
            _events([1], ["2022-06-15"]), offset_start, offset_end, unit
        )
    message = str(error.value)
    assert message.startswith("[AnalysisPeriods] Error: ")
    assert words in message


@pytest.mark.filterwarnings("ignore:.*not used yet")
def test_events_keep_their_time_resolution(good_visits, visit_semantics):
    to_the_minute = dataclasses.replace(
        visit_semantics, time_resolution="minute"
    )
    good_visits["visit_date"] = good_visits["visit_date"] + " 10:45"
    visits = Events(good_visits.iloc[1:], to_the_minute)
    periods = AnalysisPeriods.construct_from_events(visits, 0, 1)
    assert periods.semantics.time_resolution == "minute"
    assert str(periods.data["analysis_end"][0]) == "2022-03-02 10:45:00"


# ── From an age window ────────────────────────────────────────────────────


def test_ages(recwarn):
    periods = _ages(["1990-05-10", "2001-12-31"], 18, 21, identity="young")
    assert _dates(periods) == {
        1: ("2008-05-10", "2011-05-10"),
        2: ("2019-12-31", "2022-12-31"),
    }
    assert periods.identity == "young"
    assert periods.how_built == "ages 18 to 21 years"
    assert len(recwarn) == 0


def test_ages_in_months():
    periods = _ages(["2020-01-15"], 6, 18, age_unit="months")
    assert _dates(periods) == {1: ("2020-07-15", "2021-07-15")}
    assert periods.how_built == "ages 6 to 18 months"

    # 216 months is 18 years
    assert _dates(_ages(["1990-05-10"], 216, 252, age_unit="months")) == {
        1: ("2008-05-10", "2011-05-10")
    }


def test_a_birth_on_february_29():
    with pytest.warns(UserWarning, match="e.g. 2000-02-29") as caught:
        periods = _ages(["2000-02-29", "2000-03-01"], 18, 21)
    assert _dates(periods) == {
        1: ("2018-02-28", "2021-02-28"),
        2: ("2018-03-01", "2021-03-01"),
    }
    assert "1 date(s) do not exist after adding 18 years" in str(
        caught[0].message
    )


def test_a_birth_on_february_29_when_the_day_exists(recwarn):
    assert _dates(_ages(["2000-02-29"], 4, 8)) == {
        1: ("2004-02-29", "2008-02-29")
    }
    assert len(recwarn) == 0


@pytest.mark.parametrize(
    "birth, kind, words",
    [
        # this once gave a period from 1988 to 1991
        (19900510, TypeError, "must have dates, got int 19900510"),
        ("05/10/1990", ValueError, "not written like '2022-01-31'"),
        (None, ValueError, "'birth_date' contains 1 null value(s)"),
    ],
)
def test_ages_with_a_bad_birth_date(birth, kind, words):
    births = pd.Series(["1985-01-01", birth], dtype=object)
    with pytest.raises(kind) as error:
        _ages(births, 18, 21)
    message = str(error.value)
    assert message.startswith("[AnalysisPeriods] Error: [Events] Error: ")
    assert words in message


@pytest.mark.parametrize(
    "age_start, age_end, unit, kind, words",
    [
        (21, 18, "years", ValueError, "age_start (21) must be less than"),
        (18, 18, "years", ValueError, "age_start (18) must be less than"),
        (-1, 18, "years", ValueError, "age_start must be between 0 and 120"),
        (18, 121, "years", ValueError, "age_end must be between 0 and 120"),
        (6, 1441, "months", ValueError, "age_end must be between 0 and 1440"),
        (18.5, 21, "years", TypeError, "age_start must be a whole number"),
        (18, 21, "days", ValueError, "age_unit must be one of ['months'"),
    ],
)
def test_bad_ages(age_start, age_end, unit, kind, words):
    with pytest.raises(kind) as error:
        _ages(["1990-05-10"], age_start, age_end, age_unit=unit)
    message = str(error.value)
    assert message.startswith("[AnalysisPeriods] Error: ")
    assert words in message


# ── From episodes ─────────────────────────────────────────────────────────


def test_episodes(good_stays, stay_semantics):
    # it once failed when episodes had defining or descriptor columns
    stays = Episodes(good_stays, stay_semantics)
    periods = AnalysisPeriods.construct_from_episodes(
        stays, identity="time_in_care", description="Any stay"
    )
    assert _dates(periods) == {
        1: ("2022-01-01", "2022-03-09"),
        2: ("2022-05-01", "2022-05-02"),
    }
    assert periods.identity == "time_in_care"
    assert periods.description == "Any stay"
    assert periods.how_built == "first start to last end of 'stay'"
    assert stays.semantics.also_defined_by == ["hospital_id"]


def test_the_last_end_can_be_from_an_earlier_episode(
    good_stays, stay_semantics
):
    # the first stay of patient 1 now ends after the second one
    good_stays.loc[0, "discharge_date"] = "2022-04-30"
    periods = AnalysisPeriods.construct_from_episodes(
        Episodes(good_stays, stay_semantics)
    )
    assert _dates(periods)[1] == ("2022-01-01", "2022-04-30")


def test_the_order_of_the_episodes_does_not_matter(
    good_stays, stay_semantics
):
    backwards = Episodes(good_stays.iloc[::-1], stay_semantics)
    assert _dates(AnalysisPeriods.construct_from_episodes(backwards)) == {
        1: ("2022-01-01", "2022-03-09"),
        2: ("2022-05-01", "2022-05-02"),
    }


@pytest.mark.filterwarnings("ignore:.*not used yet")
def test_episodes_keep_their_time_resolution(good_stays, stay_semantics):
    to_the_minute = dataclasses.replace(
        stay_semantics, time_resolution="minute"
    )
    for name in ["admit_date", "discharge_date"]:
        good_stays[name] = good_stays[name] + " 10:45"
    periods = AnalysisPeriods.construct_from_episodes(
        Episodes(good_stays, to_the_minute)
    )
    assert periods.semantics.time_resolution == "minute"
    assert str(periods.data["analysis_end"][0]) == "2022-03-09 10:45:00"


def test_episodes_without_a_name(good_stays, stay_semantics):
    unnamed = dataclasses.replace(stay_semantics, identity=None)
    periods = AnalysisPeriods.construct_from_episodes(
        Episodes(good_stays, unnamed)
    )
    assert periods.how_built == "first start to last end of episodes"


def test_episodes_must_be_episodes(good_stays):
    with pytest.raises(TypeError, match="needs an Episodes object, got Data"):
        AnalysisPeriods.construct_from_episodes(good_stays)


# ── The name of the entities ──────────────────────────────────────────────


def test_the_name_of_the_entities_can_be_given():
    calendar = AnalysisPeriods.construct_from_calendar(
        [1], "2022-01-01", "2022-12-31", "patient_id", entity_name="patients"
    )
    assert calendar.semantics.entity_name == "patients"
    ages = _ages(["1990-05-10"], 18, 21, entity_name="patients")
    assert ages.semantics.entity_name == "patients"


def test_the_name_of_the_entities_is_their_column_by_default():
    calendar = AnalysisPeriods.construct_from_calendar(
        [1], "2022-01-01", "2022-12-31", "patient_id"
    )
    assert calendar.semantics.entity_name == "patient_id"
    assert _ages(["1990-05-10"], 18, 21).semantics.entity_name == "patient_id"


def test_the_name_of_the_entities_comes_from_the_original(
    good_visits, visit_semantics, good_stays, stay_semantics
):
    visits = Events(
        good_visits.iloc[1:],
        dataclasses.replace(visit_semantics, entity_name="patients"),
    )
    periods = AnalysisPeriods.construct_from_events(visits, 0, 30)
    assert periods.semantics.entity_name == "patients"
    stays = Episodes(
        good_stays,
        dataclasses.replace(stay_semantics, entity_name="patients"),
    )
    periods = AnalysisPeriods.construct_from_episodes(stays)
    assert periods.semantics.entity_name == "patients"


# ── In the future ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "start, words",
    [
        ("2022-01-01", ["end in the future"]),
        ("2190-01-01", ["start in the future", "end in the future"]),
    ],
)
def test_periods_in_the_future_give_a_warning(start, words):
    with pytest.warns(UserWarning) as caught:
        AnalysisPeriods.construct_from_calendar(
            [1], start, "2190-12-31", "patient_id"
        )
    assert len(caught) == len(words)
    for warning, text in zip(caught, words):
        assert text in str(warning.message)
        # the warning points at the user's line, not at eventus
        assert warning.filename == __file__


def test_nobody_to_analyze():
    with pytest.raises(ValueError, match="data has no rows"):
        AnalysisPeriods.construct_from_calendar(
            [], "2022-01-01", "2022-12-31", "patient_id"
        )
