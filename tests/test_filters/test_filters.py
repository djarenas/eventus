"""
The filters: each method returns a new data object with the rows it kept.

There is one small table for each type of filter. Everything is typed by
hand: each row is a made-up visit, stay, or period, and what it should be
after the filter.
"""
from __future__ import annotations

import datetime

import pandas as pd
import pytest

from eventus import (
    AnalysisPeriods,
    AnalysisPeriodSemantics,
    AnalysisPeriodsFilter,
    Episodes,
    EpisodeSemantics,
    EpisodesFilter,
    Events,
    EventSemantics,
    EventsFilter
)
from eventus.filters.filter_base import Filter
from eventus.filters.intervals_filter import IntervalsFilter

# the row is not in the new data object
OUT = "left out"


# ── The tables ────────────────────────────────────────────────────────────


@pytest.fixture
def visits_by_date():
    """keep_dates from 2022-01-01 to 2022-12-31"""
    return [
        # person, visit       kept
        [1, "2021-12-31",     OUT],           # the day before
        [1, "2022-01-01",     "2022-01-01"],  # the first day
        [2, "2022-06-15",     "2022-06-15"],
        [2, "2022-12-31",     "2022-12-31"],  # the last day
        [3, "2023-01-01",     OUT],           # the day after
    ]


@pytest.fixture
def stays_by_date():
    """keep_dates from 2022-01-01 to 2022-12-31. A stay is never cut."""
    return [
        # person, start, end             kept
        [1, "2021-12-01", "2021-12-31",  OUT],  # before
        [1, "2021-12-31", "2022-01-05",  OUT],  # starts one day too early
        [1, "2022-01-01", "2022-01-05",  "2022-01-01 to 2022-01-05"],
        [2, "2022-01-01", "2022-12-31",  "2022-01-01 to 2022-12-31"],
        [2, "2022-12-30", "2022-12-31",  "2022-12-30 to 2022-12-31"],
        [3, "2022-12-30", "2023-01-01",  OUT],  # ends one day too late
        [3, "2021-12-31", "2023-01-01",  OUT],  # all of it, and more
        [3, "2023-01-01", "2023-01-02",  OUT],  # after
    ]


@pytest.fixture
def periods():
    """Each person has a different period. Person 3 has none."""
    return build_periods(
        [
            [1, "2022-01-01", "2022-06-30"],
            [2, "2022-07-01", "2022-12-31"],
            [4, "2022-01-01", "2022-12-31"],  # not in the data
        ]
    )


@pytest.fixture
def visits_by_period():
    """keep_inside_periods, with the periods above"""
    return [
        # person, visit       kept
        [1, "2021-12-31",     OUT],           # the day before
        [1, "2022-01-01",     "2022-01-01"],  # the first day
        [1, "2022-06-30",     "2022-06-30"],  # the last day
        [1, "2022-07-01",     OUT],           # the day after
        # the same days, and the opposite answer: the period is another one
        [2, "2022-06-30",     OUT],
        [2, "2022-07-01",     "2022-07-01"],
        [3, "2022-06-30",     OUT],           # no period
    ]


@pytest.fixture
def stays_by_period():
    """keep_inside_periods, with the periods above"""
    return [
        # person, start, end
        #     with clip=True              with clip=False
        # before
        [1, "2021-12-01", "2021-12-31",
            OUT,                          OUT],
        # starts before
        [1, "2021-12-30", "2022-01-05",
            "2022-01-01 to 2022-01-05",   OUT],
        # only its last day is inside
        [1, "2021-12-30", "2022-01-01",
            "2022-01-01 to 2022-01-01",   OUT],
        # completely inside
        [1, "2022-03-01", "2022-03-04",
            "2022-03-01 to 2022-03-04",   "2022-03-01 to 2022-03-04"],
        # the same days as the period
        [1, "2022-01-01", "2022-06-30",
            "2022-01-01 to 2022-06-30",   "2022-01-01 to 2022-06-30"],
        # longer than the period, on both sides
        [1, "2021-12-01", "2022-07-31",
            "2022-01-01 to 2022-06-30",   OUT],
        # only its first day is inside
        [1, "2022-06-30", "2022-07-02",
            "2022-06-30 to 2022-06-30",   OUT],
        # after
        [1, "2022-07-01", "2022-07-02",
            OUT,                          OUT],
        # the same days, and another answer: the period is another one
        [2, "2022-07-01", "2022-07-02",
            "2022-07-01 to 2022-07-02",   "2022-07-01 to 2022-07-02"],
        # no period
        [3, "2022-03-01", "2022-03-04",
            OUT,                          OUT],
    ]


# ── Helpers ───────────────────────────────────────────────────────────────


def build_visits(rows) -> Events:
    """Events from rows of person, visit. The row is its name."""
    data = pd.DataFrame(
        {
            "person": [row[0] for row in rows],
            "visit":  pd.to_datetime([row[1] for row in rows]),
            "row":    range(len(rows)),
        }
    )
    return Events(
        data, EventSemantics(entity_id_col="person", date_col="visit")
    )


def build_stays(rows) -> Episodes:
    """Episodes from rows of person, start, end. The row is its name."""
    data = pd.DataFrame(
        {
            "person": [row[0] for row in rows],
            "start":  pd.to_datetime([row[1] for row in rows]),
            "end":    pd.to_datetime([row[2] for row in rows]),
            "row":    range(len(rows)),
        }
    )
    semantics = EpisodeSemantics(
        entity_id_col="person", start_time_col="start", end_time_col="end"
    )
    return Episodes(data, semantics)


def build_periods(rows, entity_col="person") -> AnalysisPeriods:
    """AnalysisPeriods from rows of person, start, end."""
    data = pd.DataFrame(
        {
            entity_col: [row[0] for row in rows],
            "start":    pd.to_datetime([row[1] for row in rows]),
            "end":      pd.to_datetime([row[2] for row in rows]),
        }
    )
    semantics = AnalysisPeriodSemantics(
        entity_id_col=entity_col, start_time_col="start", end_time_col="end"
    )
    return AnalysisPeriods(data, semantics, description="the study")


def read_visits(events: Events, n_rows: int) -> list[str]:
    """What each row became: its date, or OUT."""
    result = [OUT] * n_rows
    for row, date in zip(events.data["row"], events.data["visit"]):
        result[row] = f"{date.date()}"
    return result


def read_stays(episodes: Episodes, n_rows: int) -> list[str]:
    """What each row became: its dates, or OUT."""
    result = [OUT] * n_rows
    data = episodes.data
    for row, start, end in zip(data["row"], data["start"], data["end"]):
        result[row] = f"{start.date()} to {end.date()}"
    return result


@pytest.fixture
def visits():
    return build_visits(
        [[1, "2022-01-01"], [2, "2022-02-01"], [3, "2022-03-01"],
         [1, "2022-04-01"]]
    )


@pytest.fixture
def stays():
    return build_stays(
        [[1, "2022-01-01", "2022-01-02"], [2, "2022-02-01", "2022-02-02"],
         [3, "2022-03-01", "2022-03-02"], [1, "2022-04-01", "2022-04-02"]]
    )


# ── keep_entities ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "entity_ids",
    [[1, 3], {1, 3}, pd.Series([1, 3])],
    ids=["list", "set", "Series"]
)
def test_keep_entities_keeps_all_of_their_rows(visits, stays, entity_ids):
    few_visits = EventsFilter(visits).keep_entities(entity_ids)
    few_stays  = EpisodesFilter(stays).keep_entities(entity_ids)
    assert few_visits.data["person"].tolist() == [1, 3, 1]
    assert few_stays.data["person"].tolist() == [1, 3, 1]


def test_keep_entities_of_analysis_periods(periods):
    few = AnalysisPeriodsFilter(periods).keep_entities([1, 4])
    assert few.data["person"].tolist() == [1, 4]


# ── keep_dates ────────────────────────────────────────────────────────────


def test_keep_dates_of_events(visits_by_date):
    events = build_visits(visits_by_date)
    kept = EventsFilter(events).keep_dates("2022-01-01", "2022-12-31")
    expected = [row[-1] for row in visits_by_date]
    assert read_visits(kept, len(visits_by_date)) == expected


def test_keep_dates_of_episodes(stays_by_date):
    episodes = build_stays(stays_by_date)
    kept = EpisodesFilter(episodes).keep_dates("2022-01-01", "2022-12-31")
    expected = [row[-1] for row in stays_by_date]
    assert read_stays(kept, len(stays_by_date)) == expected


def test_keep_dates_with_only_one_limit(visits, stays):
    events, episodes = EventsFilter(visits), EpisodesFilter(stays)

    # from February 1
    kept = events.keep_dates(start="2022-02-01")
    assert kept.data["row"].tolist() == [1, 2, 3]
    kept = episodes.keep_dates(start="2022-02-01")
    assert kept.data["row"].tolist() == [1, 2, 3]

    # until March 1: the stay that ends on March 2 is left out
    kept = events.keep_dates(end="2022-03-01")
    assert kept.data["row"].tolist() == [0, 1, 2]
    kept = episodes.keep_dates(end="2022-03-01")
    assert kept.data["row"].tolist() == [0, 1]


@pytest.mark.parametrize(
    "start",
    ["2022-02-01", pd.Timestamp("2022-02-01"), datetime.date(2022, 2, 1)],
    ids=["text", "pandas", "Python"]
)
def test_keep_dates_reads_a_date(visits, start):
    kept = EventsFilter(visits).keep_dates(start=start)
    assert kept.data["row"].tolist() == [1, 2, 3]


def test_keep_dates_rounds_a_time_down_to_the_day(visits):
    my_filter = EventsFilter(visits)
    with pytest.warns(UserWarning, match="'start' .* rounded down"):
        kept = my_filter.keep_dates(start="2022-02-01 10:45")
    # the visit on February 1 is kept
    assert kept.data["row"].tolist() == [1, 2, 3]


def test_keep_dates_of_analysis_periods(periods):
    # only the second person is completely in the second half of the year
    kept = AnalysisPeriodsFilter(periods).keep_dates(start="2022-07-01")
    assert kept.data["person"].tolist() == [2]


# ── keep_inside_periods ───────────────────────────────────────────────────


def test_keep_inside_periods_of_events(visits_by_period, periods):
    events = build_visits(visits_by_period)
    kept = EventsFilter(events).keep_inside_periods(periods)
    expected = [row[-1] for row in visits_by_period]
    assert read_visits(kept, len(visits_by_period)) == expected


@pytest.mark.parametrize("clip, column", [(True, 3), (False, 4)])
def test_keep_inside_periods_of_episodes(
    stays_by_period, periods, clip, column
):
    episodes = build_stays(stays_by_period)
    kept = EpisodesFilter(episodes).keep_inside_periods(periods, clip=clip)
    expected = [row[column] for row in stays_by_period]
    assert read_stays(kept, len(stays_by_period)) == expected


def test_episodes_are_cut_by_default(stays_by_period, periods):
    episodes = build_stays(stays_by_period)
    kept = EpisodesFilter(episodes).keep_inside_periods(periods)
    expected = [row[3] for row in stays_by_period]
    assert read_stays(kept, len(stays_by_period)) == expected


# ── What comes out ────────────────────────────────────────────────────────


def test_the_result_is_a_new_data_object(visits, stays, periods):
    """The same type and semantics, and its rows are counted from 0."""
    for result, original in [
        (EventsFilter(visits).keep_entities([3]), visits),
        (EventsFilter(visits).keep_dates("2022-03-01"), visits),
        (EventsFilter(visits).keep_inside_periods(periods), visits),
        (EpisodesFilter(stays).keep_entities([3]), stays),
        (EpisodesFilter(stays).keep_dates("2022-03-01"), stays),
        (EpisodesFilter(stays).keep_inside_periods(periods), stays),
        (AnalysisPeriodsFilter(periods).keep_entities([2]), periods),
        (AnalysisPeriodsFilter(periods).keep_dates("2022-07-01"), periods),
    ]:
        assert type(result) is type(original)
        assert result is not original
        assert result.semantics == original.semantics
        assert result.data.index.tolist() == list(range(len(result)))


def test_the_original_never_changes(stays_by_period, periods):
    episodes = build_stays(stays_by_period)
    before, periods_before = episodes.data.copy(), periods.data.copy()

    my_filter = EpisodesFilter(episodes)
    my_filter.keep_entities([1])
    my_filter.keep_dates("2022-01-01")
    kept = my_filter.keep_inside_periods(periods)

    # not even if someone changes the new one
    kept.data["start"] = pd.Timestamp("1999-01-01")

    assert my_filter.data_object is episodes
    pd.testing.assert_frame_equal(episodes.data, before)
    pd.testing.assert_frame_equal(periods.data, periods_before)


def test_analysis_periods_say_that_they_were_filtered(periods):
    few = AnalysisPeriodsFilter(periods).keep_entities([1])
    assert few.description == "the study"
    assert few.how_built == f"{periods.how_built} (filtered)"
    assert "(filtered)" not in periods.how_built


def test_analysis_periods_need_at_least_one_entity(periods):
    with pytest.raises(ValueError, match="has no rows"):
        AnalysisPeriodsFilter(periods).keep_entities([99])


def test_a_filter_prints_what_it_filters(visits):
    assert repr(EventsFilter(visits)) == (
        "EventsFilter(\n"
        "  data : Events\n"
        "  rows : 4\n"
        ")"
    )


# ── Errors ────────────────────────────────────────────────────────────────


def test_each_filter_needs_its_own_data_object(visits, stays, periods):
    for filter_class, wrong, message in [
        (EventsFilter, stays, "must be of type Events, got Episodes"),
        (EpisodesFilter, visits, "must be of type Episodes, got Events"),
        (EpisodesFilter, periods, "type Episodes, got AnalysisPeriods"),
        (AnalysisPeriodsFilter, stays, "AnalysisPeriods, got Episodes"),
        (EventsFilter, visits.data, "must be of type Events, got DataFr"),
        (EpisodesFilter, stays.data, "must be of type Episodes, got DataFr"),
    ]:
        with pytest.raises(TypeError, match=message) as error:
            filter_class(wrong)
        assert str(error.value).startswith(f"[{filter_class.__name__}]")


def test_a_dataframe_fails_at_the_first_parent(stays):
    message = r"\[Filter\] Error: the data to filter must be"
    with pytest.raises(TypeError, match=message):
        EpisodesFilter(stays.data)


def test_events_fail_at_the_parent_for_intervals(visits):
    message = r"\[IntervalsFilter\] Error: the data to filter must be"
    with pytest.raises(TypeError, match=message):
        EpisodesFilter(visits)


@pytest.mark.parametrize("parent", [Filter, IntervalsFilter])
def test_the_parents_are_never_created_directly(stays, parent):
    with pytest.raises(TypeError, match="abstract"):
        parent(stays)


@pytest.mark.parametrize(
    "start, end, message",
    [
        (None,         None,         "at least one of start or end"),
        (None,         "2022-13-01", "'end' has 1 date.* '2022-13-01'"),
        ("2022-12-31", "2022-01-01", "must not be after end"),
    ]
)
def test_keep_dates_needs_dates(visits, start, end, message):
    with pytest.raises(ValueError, match=message) as error:
        EventsFilter(visits).keep_dates(start, end)
    assert "[EventsFilter] Error in keep_dates()" in str(error.value)


@pytest.mark.parametrize(
    "value, error_type, message",
    [
        # these were read as a date, and nothing said so
        (2022,         TypeError,  "got int 2022. Write them like"),  # 1970
        ("2022",       ValueError, "not written like '2022-01-31'"),
        ("01/02/2022", ValueError, "not written like '2022-01-31'"),
        ("January",    ValueError, "not written like '2022-01-31'"),
        # this one left everything out
        (pd.NaT,       ValueError, "is missing"),
    ],
    ids=["number", "only the year", "January or February", "month", "NaT"]
)
def test_keep_dates_does_not_guess(visits, stays, value, error_type, message):
    for my_filter in [EventsFilter(visits), EpisodesFilter(stays)]:
        with pytest.raises(error_type, match=f"'start' .*{message}"):
            my_filter.keep_dates(start=value)
        with pytest.raises(error_type, match=f"'end' .*{message}"):
            my_filter.keep_dates(end=value)


def test_keep_inside_periods_needs_analysis_periods(visits, stays):
    for my_filter in [EventsFilter(visits), EpisodesFilter(stays)]:
        with pytest.raises(TypeError, match="type AnalysisPeriods, got Epi"):
            my_filter.keep_inside_periods(stays)


def test_keep_inside_periods_needs_the_same_entity_column(visits, stays):
    other = build_periods([[1, "2022-01-01", "2022-12-31"]], "patient_id")
    message = "'person' in the data to filter, and 'patient_id' in the"
    for my_filter in [EventsFilter(visits), EpisodesFilter(stays)]:
        with pytest.raises(ValueError, match=message):
            my_filter.keep_inside_periods(other)
