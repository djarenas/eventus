"""
events_cleaning_report.py
EventsCleaningReport — what an EventsCleaner did, step by step.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.__about__ import __version__
from eventus.cleaners.configs.events_cleaner_config import (
    EventsCleanerConfig
)
import eventus.contracts as contracts
from eventus.reports.cleaning_report_base import CleaningReport
from eventus.reports.cleaning_step_base import CleaningStep
from eventus.semantics.event_semantics import EventSemantics
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[EventsCleaningReport] Error"


@dataclass(frozen=True, kw_only=True)
class EventsCleaningReport(CleaningReport):
    """
    I am a record of how events were cleaned: the rules, what each step
    did, and how many rows and entities are left.

    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    semantics : EventSemantics
        What the columns of the cleaned data mean.

    config : EventsCleanerConfig
        The rules that the cleaner followed.

    steps : list[CleaningStep]
        What the cleaner did, in order: RejectionStep, MergeStep, or
        ChangeStep. Each must start with the rows and entities that the
        last one ended with.

    eventus_version : str
        The version of eventus that cleaned the data. By default, this
        one.

    Examples
    --------
    >>> from eventus import EventsCleanerConfig, EventSemantics
    >>> from eventus.reports import RejectionStep
    >>> report = EventsCleaningReport(
    ...     semantics=EventSemantics(
    ...         identity="ed_visit",
    ...         entity_id_col="patient_id",
    ...         entity_name="patients",
    ...         date_col="visit_date",
    ...     ),
    ...     config=EventsCleanerConfig(),
    ...     steps=[
    ...         RejectionStep(
    ...             name="missing_dates",
    ...             n_rows_in=100,
    ...             n_rows_out=95,
    ...             n_entities_in=20,
    ...             n_entities_out=19,
    ...             reasons={"null_date": 5},
    ...         ),
    ...     ],
    ... )
    >>> report.print_report()
    Events cleaning report: ed_visit
    <BLANKLINE>
    raw data: 100 rows, 20 patients
    <BLANKLINE>
    missing_dates
      rejected: 5 rows (5.0% of raw data)
        null_date: 5
      left: 95 rows, 19 patients
    <BLANKLINE>
    clean data: 95 rows (95.0% of raw data), 19 patients
    total: 5 rejected, 0 changed, 0 merged
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleaningReport
    semantics:       EventSemantics
    config:          EventsCleanerConfig
    steps:           tuple[CleaningStep, ...]
    eventus_version: str = __version__

    # Populated at this level: none

    # What was cleaned
    KIND = "events"

    # The cleaning steps allowed for Events objects
    STEP_NAMES = contracts.EVENTS_CLEANING_STEPS

    def __post_init__(self) -> None:
        # Parent constructor: semantics, config, steps, and version
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics and the config are for events
        utils.validate_type(
            self.semantics, "semantics", EventSemantics, _ERROR_PREFIX
        )
        utils.validate_type(
            self.config, "config", EventsCleanerConfig, _ERROR_PREFIX
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
