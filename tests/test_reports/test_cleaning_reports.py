"""CleaningReport and its children: the cleaning steps, in order."""
from __future__ import annotations

import dataclasses

import pytest
import yaml

import eventus
from eventus import (
    AnalysisPeriodsCleanerConfig,
    EpisodesCleanerConfig,
    EventsCleanerConfig
)
from eventus.cleaners.configs import IntervalsMergeConfig
from eventus.reports import (
    AnalysisPeriodsCleaningReport,
    ChangeStep,
    DropColumnsStep,
    EpisodesCleaningReport,
    EventsCleaningReport,
    MergeStep,
    RejectionStep,
)
from eventus.reports.cleaning_report_base import CleaningReport
from eventus.reports.intervals_cleaning_report import (
    IntervalsCleaningReport
)
from eventus.reports.reports_utils import format_percent

CHILDREN = [
    EpisodesCleaningReport,
    EventsCleaningReport,
    AnalysisPeriodsCleaningReport,
]

all_classes = pytest.mark.parametrize("cls", CHILDREN)


@pytest.fixture
def good(
    episode_semantics,
    event_semantics,
    analysis_period_semantics,
    good_rejection,
    good_merge,
    good_change,
    good_events_merge,
    good_events_change,
    good_periods_merge,
):
    """
    The good arguments of each class. In all, the steps have
    rows: 100, 95, 80, 80, and entities: 20, 19, 19, 19.
    """
    return {
        EpisodesCleaningReport: {
            "semantics": episode_semantics,
            "config": EpisodesCleanerConfig(
                causality_errors="swap",
                merge_config=IntervalsMergeConfig(meaningful_gap_days=1),
            ),
            "steps": [
                RejectionStep(**good_rejection),
                MergeStep(**good_merge),
                ChangeStep(**good_change),
            ],
        },
        EventsCleaningReport: {
            "semantics": event_semantics,
            "config": EventsCleanerConfig(),
            "steps": [
                RejectionStep(**good_rejection),
                MergeStep(**good_events_merge),
                ChangeStep(**good_events_change),
            ],
        },
        AnalysisPeriodsCleaningReport: {
            "semantics": analysis_period_semantics,
            "config": AnalysisPeriodsCleanerConfig(
                causality_errors="swap", several_periods="first_to_last"
            ),
            "steps": [
                RejectionStep(**good_rejection),
                MergeStep(**good_periods_merge),
                ChangeStep(**good_change),
            ],
        },
    }


def _fails(error_type, cls, arguments, **changes) -> str:
    """Check that the report cannot be created, and return the message."""
    with pytest.raises(error_type) as error:
        cls(**{**arguments, **changes})
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    return message


def _reject_all(rows, entities):
    """One step that rejects every row."""
    return RejectionStep(
        name="missing_entity_ids",
        n_rows_in=rows,
        n_rows_out=0,
        n_entities_in=entities,
        n_entities_out=0,
        reasons={"null_entity_id": rows},
    )


# ── The parents ───────────────────────────────────────────────────────────


def test_parent_cannot_be_created(good):
    with pytest.raises(TypeError) as error:
        CleaningReport(**good[EpisodesCleaningReport])
    for cls in CHILDREN:
        assert cls.__name__ in str(error.value)


def test_interval_parent_cannot_be_created(good):
    with pytest.raises(TypeError) as error:
        IntervalsCleaningReport(**good[EpisodesCleaningReport])
    message = str(error.value)
    assert message.startswith("[IntervalsCleaningReport] Error: ")
    assert (
        "Use EpisodesCleaningReport or AnalysisPeriodsCleaningReport."
    ) in message


def test_events_are_not_intervals():
    assert issubclass(EpisodesCleaningReport, IntervalsCleaningReport)
    assert issubclass(AnalysisPeriodsCleaningReport, IntervalsCleaningReport)
    assert not issubclass(EventsCleaningReport, IntervalsCleaningReport)


@pytest.mark.parametrize("cls", [IntervalsCleaningReport, *CHILDREN])
def test_children_repeat_the_inherited_fields(cls):
    """Semantics and config are narrower in the children; the rest is not."""
    restated = {f.name: (f.type, f.default) for f in dataclasses.fields(cls)}
    for f in dataclasses.fields(CleaningReport):
        assert f.name in cls.__annotations__
        if f.name not in ("semantics", "config"):
            assert restated[f.name] == (f.type, f.default)


@all_classes
def test_errors_from_the_parent_name_every_class(good, cls):
    message = _fails(ValueError, cls, good[cls], steps=[])
    between = (
        "[IntervalsCleaningReport] Error: "
        if issubclass(cls, IntervalsCleaningReport)
        else ""
    )
    assert message.startswith(
        f"[{cls.__name__}] Error: {between}[CleaningReport] Error: "
    )


# ── What a report needs ───────────────────────────────────────────────────


@all_classes
def test_arguments_must_be_named(good, cls):
    with pytest.raises(TypeError, match="positional"):
        cls(*good[cls].values())


@all_classes
@pytest.mark.parametrize("bad", [None, "ed_visit", {}])
def test_semantics_must_be_semantics(good, cls, bad):
    message = _fails(TypeError, cls, good[cls], semantics=bad)
    assert "'semantics' must be of type Semantics" in message


@all_classes
@pytest.mark.parametrize("bad", [None, {"date_floor": "2010-01-01"}])
def test_config_must_be_a_config(good, cls, bad):
    message = _fails(TypeError, cls, good[cls], config=bad)
    assert "'config' must be of type CleanerConfig" in message


def test_episodes_need_their_own_semantics_and_config(good, event_semantics):
    arguments = good[EpisodesCleaningReport]
    message = _fails(
        TypeError,
        EpisodesCleaningReport,
        arguments,
        semantics=event_semantics,
    )
    # the first class that notices is the one for intervals
    assert "must be of type IntervalSemantics, got EventSemantics" in message
    message = _fails(
        TypeError,
        EpisodesCleaningReport,
        arguments,
        config=EventsCleanerConfig(),
    )
    assert (
        "must be of type IntervalsCleanerConfig, got EventsCleanerConfig"
        in message
    )


def test_periods_need_their_own_semantics_and_config(good, episode_semantics):
    """Episodes are intervals too, so only the last class notices."""
    arguments = good[AnalysisPeriodsCleaningReport]
    message = _fails(
        TypeError,
        AnalysisPeriodsCleaningReport,
        arguments,
        semantics=episode_semantics,
    )
    assert (
        "must be of type AnalysisPeriodSemantics, got EpisodeSemantics"
        in message
    )
    message = _fails(
        TypeError,
        AnalysisPeriodsCleaningReport,
        arguments,
        config=EpisodesCleanerConfig(),
    )
    assert (
        "must be of type AnalysisPeriodsCleanerConfig, "
        "got EpisodesCleanerConfig"
    ) in message


def test_events_need_their_own_semantics_and_config(good, episode_semantics):
    arguments = good[EventsCleaningReport]
    message = _fails(
        TypeError,
        EventsCleaningReport,
        arguments,
        semantics=episode_semantics,
    )
    assert "must be of type EventSemantics, got EpisodeSemantics" in message
    message = _fails(
        TypeError,
        EventsCleaningReport,
        arguments,
        config=EpisodesCleanerConfig(),
    )
    assert (
        "must be of type EventsCleanerConfig, got EpisodesCleanerConfig"
        in message
    )


@all_classes
@pytest.mark.parametrize("bad", ["", "  ", None, 1.0])
def test_version_must_be_text(good, cls, bad):
    message = _fails(ValueError, cls, good[cls], eventus_version=bad)
    assert "'eventus_version' must be a non-empty string" in message


@all_classes
def test_version_is_this_one_by_default(good, cls):
    assert cls(**good[cls]).eventus_version == eventus.__version__


# ── Steps ─────────────────────────────────────────────────────────────────


@all_classes
def test_at_least_one_step(good, cls):
    message = _fails(ValueError, cls, good[cls], steps=[])
    assert "'steps' must have at least one step" in message


@all_classes
@pytest.mark.parametrize("bad", [None, "merge", {"merge": 1}])
def test_steps_must_be_a_list(good, cls, bad):
    message = _fails(TypeError, cls, good[cls], steps=bad)
    assert "'steps' must be a list of cleaning steps" in message


@all_classes
def test_every_step_must_be_a_step(good, cls):
    steps = good[cls]["steps"]
    message = _fails(TypeError, cls, good[cls], steps=[steps[0], "merge"])
    assert "'steps[1]' must be of type CleaningStep, got str" in message


@all_classes
def test_steps_must_connect_in_rows(good, cls):
    steps = good[cls]["steps"]
    # without the merge, 95 rows become 80 with no explanation
    message = _fails(ValueError, cls, good[cls], steps=[steps[0], steps[2]])
    assert f"'n_rows_in of step {steps[2].name}' (80)" in message
    assert "'n_rows_out of step missing_dates' (95)" in message


@all_classes
def test_steps_must_connect_in_entities(good, cls):
    steps = good[cls]["steps"]
    other = dataclasses.replace(steps[1], n_entities_in=18, n_entities_out=18)
    message = _fails(ValueError, cls, good[cls], steps=[steps[0], other])
    assert f"'n_entities_in of step {steps[1].name}' (18)" in message
    assert "'n_entities_out of step missing_dates' (19)" in message


@all_classes
def test_steps_must_be_in_order(good, cls):
    steps = good[cls]["steps"]
    _fails(ValueError, cls, good[cls], steps=[steps[1], steps[0]])


# typed by hand, so a change in contracts.py is noticed here
ANY_DATA = [
    "missing_names",
    "unreadable_numbers",
    "missing_entity_ids",
    "unreadable_dates",
    "finer_than_resolution",
    "coarser_than_resolution",
    "missing_dates",
    "outside_date_limits",
    "columns_not_in_semantics",
    "duplicates",
]
ONLY_INTERVALS = ["one_date_missing", "causality", "close_in_time"]
ONLY_EVENTS = ["same_date"]
ONLY_PERIODS = ["one_period_per_entity"]


@pytest.mark.parametrize(
    "cls, names",
    [
        (CleaningReport, ANY_DATA),
        (IntervalsCleaningReport, ANY_DATA + ONLY_INTERVALS),
        (EpisodesCleaningReport, ANY_DATA + ONLY_INTERVALS),
        (EventsCleaningReport, ANY_DATA + ONLY_EVENTS),
        (
            AnalysisPeriodsCleaningReport,
            ANY_DATA + ONLY_INTERVALS + ONLY_PERIODS,
        ),
    ],
)
def test_the_steps_of_each_class(cls, names):
    assert sorted(cls.STEP_NAMES) == sorted(names)


@pytest.mark.parametrize(
    "cls, kind, name",
    [
        *[(EventsCleaningReport, "events", n) for n in ONLY_INTERVALS],
        *[(EpisodesCleaningReport, "episodes", n) for n in ONLY_EVENTS],
        *[(EpisodesCleaningReport, "episodes", n) for n in ONLY_PERIODS],
        (AnalysisPeriodsCleaningReport, "analysis periods", "same_date"),
        (EventsCleaningReport, "events", "Duplicates"),
        (EpisodesCleaningReport, "episodes", "merge"),
    ],
)
def test_steps_that_do_not_belong(good, good_rejection, cls, kind, name):
    step = RejectionStep(**{**good_rejection, "name": name})
    message = _fails(ValueError, cls, good[cls], steps=[step])
    assert f"{name!r} is not a step in cleaning {kind}" in message
    # and it says which ones are
    assert "The steps are: missing_names, unreadable_numbers, " in message


# ── Totals ────────────────────────────────────────────────────────────────


@all_classes
def test_totals(good, cls):
    report = cls(**good[cls])
    assert (report.n_rows_in, report.n_rows_out) == (100, 80)
    assert (report.n_entities_in, report.n_entities_out) == (20, 19)
    assert report.n_entities_lost == 1
    assert report.n_rows_rejected == 5
    assert report.n_rows_merged == 15
    assert report.n_rows_changed == 7


@all_classes
def test_totals_add_up_steps_of_the_same_kind(good, cls):
    more = RejectionStep(
        name="duplicates",
        n_rows_in=80,
        n_rows_out=70,
        n_entities_in=19,
        n_entities_out=19,
        reasons={"duplicate_row": 10},
    )
    good[cls]["steps"].append(more)
    report = cls(**good[cls])
    assert report.n_rows_rejected == 15
    assert report.n_rows_out == 70


@all_classes
def test_dropped_columns_are_not_in_the_totals(good, good_drop_columns, cls):
    # after the first step: 95 rows and 19 entities
    good[cls]["steps"].insert(1, DropColumnsStep(**good_drop_columns))
    report = cls(**good[cls])
    assert report.n_rows_rejected == 5
    assert report.n_rows_merged == 15
    assert report.n_rows_changed == 7
    assert "    insurer\n    notes\n" in report._format_report()


# ── A report does not change ──────────────────────────────────────────────


@all_classes
def test_a_report_cannot_be_changed(good, cls):
    report = cls(**good[cls])
    with pytest.raises(dataclasses.FrozenInstanceError):
        report.steps = ()


@all_classes
def test_a_report_keeps_its_own_copies(good, cls):
    arguments = good[cls]
    report = cls(**arguments)
    arguments["semantics"].identity = "something_else"
    arguments["config"].date_floor = "2010-01-01"
    arguments["steps"].clear()
    assert report.semantics.identity in (
        "hospital_stay", "ed_visit", "medicaid_2022"
    )
    assert report.config.date_floor == "1920-01-01"
    assert len(report.steps) == 3


# ── Saving ────────────────────────────────────────────────────────────────

EPISODES_YAML = f"""\
report: EpisodesCleaningReport
eventus_version: {eventus.__version__}
identity: hospital_stay
entity_name: patients
n_rows_in: 100
n_rows_rejected: 5
n_rows_merged: 15
n_rows_changed: 7
n_rows_out: 80
n_entities_in: 20
n_entities_out: 19
config:
  input_date_format: null
  missing_names: null
  drop_columns_not_in_semantics: true
  drop_duplicate_rows: true
  date_floor: '1920-01-01'
  date_ceiling: '2100-01-01'
  merge_config:
    descriptor_cols: {{}}
    keep_original_rows: false
    meaningful_gap_days: 1
  coalesce_dates: false
  causality_errors: swap
steps:
- action: rejected
  name: missing_dates
  n_rows_in: 100
  n_rows_out: 95
  n_entities_in: 20
  n_entities_out: 19
  reasons:
    null_start_date: 3
    null_end_date: 4
- action: merged
  name: close_in_time
  n_rows_in: 95
  n_rows_out: 80
  n_entities_in: 19
  n_entities_out: 19
  reasons:
    overlapping: 9
    same_day: 6
  settings:
    meaningful_gap_days: 1
  reasons_by_column:
    hospital_id:
      A:
        overlapping: 9
        same_day: 2
      B:
        same_day: 4
- action: changed
  name: causality
  n_rows_in: 80
  n_rows_out: 80
  n_entities_in: 19
  n_entities_out: 19
  reasons:
    end_before_start_swapped: 7
  settings:
    causality_errors: swap
  n_rows_changed: 7
"""


def test_save_to_yaml(good, tmp_path):
    path = tmp_path / "report.yaml"
    report = EpisodesCleaningReport(**good[EpisodesCleaningReport])
    report.save_to_yaml(path)
    assert path.read_text(encoding="utf-8") == EPISODES_YAML


@all_classes
def test_the_saved_config_can_clean_again(good, cls, tmp_path):
    path = tmp_path / "report.yaml"
    report = cls(**good[cls])
    report.save_to_yaml(path)
    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    config = type(report.config).build_from_dict(saved["config"])
    assert config == report.config


def test_names_with_accents_are_saved_as_they_are(good, tmp_path):
    arguments = good[EventsCleaningReport]
    arguments["semantics"].identity = "hospitalización"
    path = tmp_path / "report.yaml"
    EventsCleaningReport(**arguments).save_to_yaml(path)
    assert "identity: hospitalización\n" in path.read_text(encoding="utf-8")


# ── Printing ──────────────────────────────────────────────────────────────


def test_print_report(good, capsys):
    EpisodesCleaningReport(**good[EpisodesCleaningReport]).print_report()
    assert capsys.readouterr().out == (
        "Episodes cleaning report: hospital_stay\n"
        "\n"
        "raw data: 100 rows, 20 patients\n"
        "\n"
        "missing_dates\n"
        "  rejected: 5 rows (5.0% of raw data)\n"
        "    null_end_date: 4\n"
        "    null_start_date: 3\n"
        "  left: 95 rows, 19 patients\n"
        "\n"
        "close_in_time\n"
        "  rule: meaningful_gap_days = 1\n"
        "  merged: 15 rows (15.0% of raw data)\n"
        "    overlapping: 9\n"
        "    same_day: 6\n"
        "  by hospital_id: 2 values, see the YAML\n"
        "  left: 80 rows, 19 patients\n"
        "\n"
        "causality\n"
        "  rule: causality_errors = swap\n"
        "  changed: 7 rows (7.0% of raw data)\n"
        "    end_before_start_swapped: 7\n"
        "  left: 80 rows, 19 patients\n"
        "\n"
        "clean data: 80 rows (80.0% of raw data), 19 patients\n"
        "total: 5 rejected, 7 changed, 15 merged\n"
        "A row with two reasons is counted under each.\n"
    )


def test_entities_without_a_name_are_called_by_their_column(good, capsys):
    arguments = good[EventsCleaningReport]
    arguments["semantics"].entity_name = "patient_id"
    EventsCleaningReport(**arguments).print_report()
    printed = capsys.readouterr().out
    assert "raw data: 100 rows, 20 unique patient_id\n" in printed
    assert "  left: 95 rows, 19 unique patient_id\n" in printed


def test_print_report_of_events_without_identity(good, capsys):
    arguments = good[EventsCleaningReport]
    arguments["semantics"].identity = None
    arguments["steps"] = arguments["steps"][1:2]
    EventsCleaningReport(**arguments).print_report()
    printed = capsys.readouterr().out
    assert printed.startswith("Events cleaning report\n")
    assert "total: 0 rejected, 0 changed, 15 merged\n" in printed
    assert "two reasons" not in printed
    assert "No rows" not in printed


def test_print_report_when_no_rows_are_left(good, capsys):
    arguments = good[EventsCleaningReport]
    arguments["steps"] = [_reject_all(rows=1234, entities=5)]
    EventsCleaningReport(**arguments).print_report()
    printed = capsys.readouterr().out
    assert "rejected: 1,234 rows (100.0% of raw data)" in printed
    assert "clean data: 0 rows (0.0% of raw data), 0 patients" in printed
    assert "No rows are left. The reasons are listed above." in printed


def test_print_report_when_there_was_nothing_to_clean(good, capsys):
    arguments = good[EventsCleaningReport]
    arguments["steps"] = [_reject_all(rows=0, entities=0)]
    EventsCleaningReport(**arguments).print_report()
    printed = capsys.readouterr().out
    assert "%" not in printed
    assert "clean data: 0 rows, 0 patients" in printed
    assert "There were no rows to clean." in printed
    assert "No rows are left" not in printed


@pytest.mark.parametrize(
    "part, whole, expected",
    [
        (0, 1000, "0.0%"),
        (1, 1001, "<0.1%"),
        (1, 1000, "0.1%"),
        (1, 3, "33.3%"),
        (999, 1000, "99.9%"),
        (1000, 1001, ">99.9%"),
        (1000, 1000, "100.0%"),
        (0, 0, ""),
    ],
)
def test_format_percent(part, whole, expected):
    assert format_percent(part, whole) == expected


@all_classes
def test_repr(good, cls):
    identity = good[cls]["semantics"].identity
    assert repr(cls(**good[cls])) == (
        f"{cls.__name__}(\n"
        f"  identity : '{identity}'\n"
        f"  steps    : 3\n"
        f"  rows     : 100 -> 80\n"
        f"  entities : 20 -> 19\n"
        f")"
    )
