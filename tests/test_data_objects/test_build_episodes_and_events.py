"""
Episodes built from events, and events built from episodes.

Every expected date was worked out by hand.
"""
from __future__ import annotations

import dataclasses

import pytest

from eventus import AnalysisPeriods, Episodes, Events


def _text(column):
    """Dates as text, without the time."""
    return [str(date.date()) for date in column]


@pytest.fixture
def visits(good_visits, visit_semantics):
    return Events(good_visits, visit_semantics)


@pytest.fixture
def stays(good_stays, stay_semantics):
    return Episodes(good_stays, stay_semantics)


# ── Episodes from events ──────────────────────────────────────────────────


@pytest.mark.parametrize(
    "offset_start, offset_end, unit, starts, ends",
    [
        (0, 30, "days",
         ["2022-01-01", "2022-03-01", "2022-05-01"],
         ["2022-01-31", "2022-03-31", "2022-05-31"]),
        (0, 0, "days",
         ["2022-01-01", "2022-03-01", "2022-05-01"],
         ["2022-01-01", "2022-03-01", "2022-05-01"]),
        (-1, 1, "days",
         ["2021-12-31", "2022-02-28", "2022-04-30"],
         ["2022-01-02", "2022-03-02", "2022-05-02"]),
        (1, 2, "months",
         ["2022-02-01", "2022-04-01", "2022-06-01"],
         ["2022-03-01", "2022-05-01", "2022-07-01"]),
        (-1, 0, "years",
         ["2021-01-01", "2021-03-01", "2021-05-01"],
         ["2022-01-01", "2022-03-01", "2022-05-01"]),
    ],
)
def test_episodes_from_events(
    visits, offset_start, offset_end, unit, starts, ends, recwarn
):
    episodes = Episodes.construct_from_events(
        visits, offset_start, offset_end, unit
    )
    assert type(episodes) is Episodes
    assert _text(episodes.data["episode_start"]) == starts
    assert _text(episodes.data["episode_end"]) == ends
    assert list(episodes.data["patient_id"]) == [1, 1, 2]
    assert len(recwarn) == 0


def test_episodes_keep_what_describes_the_events(visits):
    episodes = Episodes.construct_from_events(visits, 0, 30)
    assert list(episodes.data["hospital_id"]) == ["A", "B", "A"]
    assert list(episodes.data["diagnosis"]) == ["asthma", "flu", "asthma"]
    assert list(episodes.data["visit_id"]) == [201, 202, 203]
    assert "visit_date" not in episodes.data.columns

    semantics = episodes.semantics
    assert semantics.entity_id_col == "patient_id"
    assert semantics.start_time_col == "episode_start"
    assert semantics.end_time_col == "episode_end"
    assert semantics.also_defined_by == ["hospital_id"]
    assert list(semantics.descriptor_cols) == ["diagnosis"]
    assert semantics.episode_id_col == "visit_id"


def test_episodes_can_overlap(visits):
    # 2022-01-01 to 2022-04-11, and 2022-03-01 to 2022-06-09
    episodes = Episodes.construct_from_events(visits, 0, 100)
    assert _text(episodes.data["episode_end"])[:2] == [
        "2022-04-11", "2022-06-09"
    ]


def test_the_end_of_a_short_month_gives_a_warning(
    good_visits, visit_semantics
):
    good_visits.loc[0, "visit_date"] = "2022-01-31"
    visits = Events(good_visits, visit_semantics)
    message = r"\[Episodes\] Warning: 1 date\(s\) do not exist"
    with pytest.warns(UserWarning, match=message) as caught:
        episodes = Episodes.construct_from_events(visits, 0, 1, "months")
    assert _text(episodes.data["episode_end"])[0] == "2022-02-28"
    # the warning points at the user's line, not at eventus
    assert [warning.filename for warning in caught] == [__file__]


@pytest.mark.parametrize(
    "offset_start, offset_end, unit, kind, words",
    [
        (5, 1, "days", ValueError, "offset_start (5) must not be after"),
        (0, 1.5, "days", TypeError, "offset_end must be a whole number"),
        (0, 1, "weeks", ValueError, "unit must be one of"),
    ],
)
def test_bad_offsets(visits, offset_start, offset_end, unit, kind, words):
    with pytest.raises(kind) as error:
        Episodes.construct_from_events(visits, offset_start, offset_end, unit)
    assert str(error.value).startswith("[Episodes] Error: ")
    assert words in str(error.value)


def test_episodes_need_events(stays):
    with pytest.raises(TypeError) as error:
        Episodes.construct_from_events(stays, 0, 30)
    assert str(error.value) == (
        "[Episodes] Error: construct_from_events needs an Events object, "
        "got Episodes"
    )


# ── Events from episodes ──────────────────────────────────────────────────


@pytest.mark.parametrize(
    "which, dates",
    [
        ("start", ["2022-01-01", "2022-03-01", "2022-05-01"]),
        ("end", ["2022-01-05", "2022-03-09", "2022-05-02"]),
    ],
)
def test_events_from_episodes(stays, which, dates):
    events = Events.construct_from_episodes(stays, which)
    assert type(events) is Events
    assert _text(events.data["event_date"]) == dates
    assert list(events.data["patient_id"]) == [1, 1, 2]
    assert events.semantics.identity == f"stay_{which}"


def test_events_keep_what_describes_the_episodes(stays):
    discharges = Events.construct_from_episodes(stays, "end")
    assert list(discharges.data["hospital_id"]) == ["A", "B", "A"]
    assert list(discharges.data["diagnosis"]) == ["asthma", "flu", "asthma"]
    assert list(discharges.data["stay_id"]) == [101, 102, 103]
    # events have no type, but the column is still there
    types = list(discharges.data["stay_type"])
    assert types == ["urgent", "planned", "urgent"]
    assert "admit_date" not in discharges.data.columns
    assert "discharge_date" not in discharges.data.columns

    semantics = discharges.semantics
    assert semantics.entity_id_col == "patient_id"
    assert semantics.date_col == "event_date"
    assert semantics.also_defined_by == ["hospital_id"]
    assert list(semantics.descriptor_cols) == ["diagnosis"]
    assert semantics.event_id_col == "stay_id"


@pytest.mark.parametrize("which", ["middle", "Start", None, 1])
def test_which_must_be_start_or_end(stays, which):
    with pytest.raises(ValueError, match="which must be 'start' or 'end'"):
        Events.construct_from_episodes(stays, which)


def test_events_need_episodes(visits):
    with pytest.raises(TypeError) as error:
        Events.construct_from_episodes(visits, "start")
    assert str(error.value) == (
        "[Events] Error: construct_from_episodes needs an Episodes object, "
        "got Events"
    )


# ── Both ways ─────────────────────────────────────────────────────────────


def test_names(good_visits, visit_semantics, visits, stays):
    built = Episodes.construct_from_events
    assert built(visits, 0, 30).semantics.identity == "visit_episode"
    named = built(visits, 0, 30, identity="treatment")
    assert named.semantics.identity == "treatment"

    discharges = Events.construct_from_episodes(stays, "end", "discharge")
    assert discharges.semantics.identity == "discharge"

    unnamed = dataclasses.replace(visit_semantics, identity=None)
    episodes = built(Events(good_visits, unnamed), 0, 30)
    assert episodes.semantics.identity is None
    events = Events.construct_from_episodes(episodes, "start")
    assert events.semantics.identity is None


def test_the_name_of_the_entities_is_kept(
    good_visits, visit_semantics, visits, stays
):
    episodes = Episodes.construct_from_events(visits, 0, 30)
    assert episodes.semantics.entity_name == "patient_id"

    patients = dataclasses.replace(visit_semantics, entity_name="patients")
    episodes = Episodes.construct_from_events(
        Events(good_visits, patients), 0, 30
    )
    assert episodes.semantics.entity_name == "patients"
    events = Events.construct_from_episodes(episodes, "end")
    assert events.semantics.entity_name == "patients"


@pytest.mark.filterwarnings("ignore:.*not used yet")
def test_the_time_resolution_is_kept(good_visits, visit_semantics):
    to_the_minute = dataclasses.replace(
        visit_semantics, time_resolution="minute"
    )
    good_visits["visit_date"] = good_visits["visit_date"] + " 10:45"
    episodes = Episodes.construct_from_events(
        Events(good_visits, to_the_minute), 0, 1
    )
    assert episodes.semantics.time_resolution == "minute"
    assert str(episodes.data["episode_end"][0]) == "2022-01-02 10:45:00"

    events = Events.construct_from_episodes(episodes, "end")
    assert events.semantics.time_resolution == "minute"
    assert str(events.data["event_date"][0]) == "2022-01-02 10:45:00"


def test_the_originals_are_not_changed(visits, stays):
    visits_before, stays_before = visits.data.copy(), stays.data.copy()
    episodes = Episodes.construct_from_events(visits, 0, 30)
    episodes.data.loc[0, "patient_id"] = 99
    discharges = Events.construct_from_episodes(stays, "end")
    discharges.data.loc[0, "patient_id"] = 99
    assert visits.data.equals(visits_before)
    assert stays.data.equals(stays_before)


def test_a_column_name_that_is_already_taken(
    good_visits, visit_semantics, good_stays, stay_semantics
):
    good_visits["episode_end"] = "x"
    with pytest.raises(ValueError, match=r"already have \['episode_end'\]"):
        Episodes.construct_from_events(
            Events(good_visits, visit_semantics), 0, 30
        )
    good_stays["event_date"] = "x"
    with pytest.raises(ValueError, match=r"already have \['event_date'\]"):
        Events.construct_from_episodes(
            Episodes(good_stays, stay_semantics), "end"
        )


def test_there_and_back(visits):
    # visits, to 30-day episodes, and back to the day each one started
    episodes = Episodes.construct_from_events(visits, 0, 30)
    events = Events.construct_from_episodes(episodes, "start")
    assert _text(events.data["event_date"]) == _text(visits.data["visit_date"])
    assert events.semantics.identity == "visit_episode_start"


def test_from_stays_to_discharges_to_analysis_periods(
    good_stays, stay_semantics
):
    # one stay per patient: 30 days after each discharge
    stays = Episodes(good_stays.iloc[1:], stay_semantics)
    discharges = Events.construct_from_episodes(stays, "end")
    periods = AnalysisPeriods.construct_from_events(discharges, 0, 30)
    starts = _text(periods.data["analysis_start"])
    ends = _text(periods.data["analysis_end"])
    assert starts == ["2022-03-09", "2022-05-02"]
    assert ends == ["2022-04-08", "2022-06-01"]
    assert periods.how_built == "0 to 30 days after 'stay_end'"
