"""
episodes_cleaning_report.py
EpisodesCleaningReport — what an EpisodesCleaner did, step by step.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.__about__ import __version__
from eventus.cleaners.configs.episodes_cleaner_config import (
    EpisodesCleanerConfig
)
from eventus.reports.cleaning_step_base import CleaningStep
from eventus.reports.intervals_cleaning_report import (
    IntervalsCleaningReport
)
from eventus.semantics.episode_semantics import EpisodeSemantics
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[EpisodesCleaningReport] Error"


@dataclass(frozen=True, kw_only=True)
class EpisodesCleaningReport(IntervalsCleaningReport):
    """
    I am a record of how episodes were cleaned: the rules, what each step
    did, and how many rows and entities are left.

    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    semantics : EpisodeSemantics
        What the columns of the cleaned data mean.

    config : EpisodesCleanerConfig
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
    >>> from eventus import EpisodesCleanerConfig, EpisodeSemantics
    >>> from eventus.reports import MergeStep, RejectionStep
    >>> report = EpisodesCleaningReport(
    ...     semantics=EpisodeSemantics(
    ...         identity="hospital_stay",
    ...         entity_id_col="patient_id",
    ...         entity_name="patients",
    ...         start_time_col="admit_date",
    ...         end_time_col="discharge_date",
    ...     ),
    ...     config=EpisodesCleanerConfig(),
    ...     steps=[
    ...         RejectionStep(
    ...             name="missing_dates",
    ...             n_rows_in=100,
    ...             n_rows_out=95,
    ...             n_entities_in=20,
    ...             n_entities_out=19,
    ...             reasons={"null_start_date": 5},
    ...         ),
    ...         MergeStep(
    ...             name="close_in_time",
    ...             n_rows_in=95,
    ...             n_rows_out=80,
    ...             n_entities_in=19,
    ...             n_entities_out=19,
    ...             reasons={"overlapping": 9, "same_day": 6},
    ...             settings={"meaningful_gap_days": 1},
    ...         ),
    ...     ],
    ... )
    >>> report.print_report()
    Episodes cleaning report: hospital_stay
    <BLANKLINE>
    raw data: 100 rows, 20 patients
    <BLANKLINE>
    missing_dates
      rejected: 5 rows (5.0% of raw data)
        null_start_date: 5
      left: 95 rows, 19 patients
    <BLANKLINE>
    close_in_time
      rule: meaningful_gap_days = 1
      merged: 15 rows (15.0% of raw data)
        overlapping: 9
        same_day: 6
      left: 80 rows, 19 patients
    <BLANKLINE>
    clean data: 80 rows (80.0% of raw data), 19 patients
    total: 5 rejected, 0 changed, 15 merged
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleaningReport and IntervalsCleaningReport
    semantics:       EpisodeSemantics
    config:          EpisodesCleanerConfig
    steps:           tuple[CleaningStep, ...]
    eventus_version: str = __version__

    # Populated at this level: none

    # What was cleaned
    KIND = "episodes"

    def __post_init__(self) -> None:
        # Parent constructor: semantics, config, steps, and version
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics and the config are for episodes
        utils.validate_type(
            self.semantics, "semantics", EpisodeSemantics, _ERROR_PREFIX
        )
        utils.validate_type(
            self.config, "config", EpisodesCleanerConfig, _ERROR_PREFIX
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
