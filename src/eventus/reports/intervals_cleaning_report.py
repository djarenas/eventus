"""
intervals_cleaning_report.py
IntervalsCleaningReport — the parent of cleaning reports about data with a
start and an end.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.__about__ import __version__
import eventus.contracts as contracts
from eventus.semantics.interval_semantics import IntervalSemantics
from eventus.cleaners.configs.intervals_cleaner_config import (
    IntervalsCleanerConfig
)
import eventus.reports.reports_utils as utils
from eventus.reports.cleaning_report_base import CleaningReport
from eventus.reports.cleaning_step_base import CleaningStep

_ERROR_PREFIX = "[IntervalsCleaningReport] Error"


@dataclass(frozen=True, kw_only=True)
class IntervalsCleaningReport(CleaningReport):
    """
    I am what the cleaning reports about data with a start and an end have
    in common: the steps that only such data can have, such as causality.

    I am never created directly. A child is about one kind of data, checks
    its semantics and config, and has its own __repr__.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    semantics : IntervalSemantics
        What the columns of the cleaned data mean.

    config : IntervalsCleanerConfig
        The rules that the cleaner followed.

    steps : list[CleaningStep]
        What the cleaner did, in order. Each must start with the rows and
        entities that the last one ended with.

    eventus_version : str
        The version of eventus that cleaned the data. By default, this
        one.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleaningReport
    semantics:       IntervalSemantics
    config:          IntervalsCleanerConfig
    steps:           tuple[CleaningStep, ...]
    eventus_version: str = __version__

    # Populated at this level: none

    # The cleaning steps allowed for data with a start and an end
    STEP_NAMES = contracts.INTERVALS_CLEANING_STEPS

    def __post_init__(self) -> None:
        if type(self) is IntervalsCleaningReport:
            raise TypeError(
                f"{_ERROR_PREFIX}: IntervalsCleaningReport is a parent "
                f"class. Use EpisodesCleaningReport or "
                f"AnalysisPeriodsCleaningReport."
            )
        # Parent constructor: semantics, config, steps, and version
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics and the config are for data with a start and an end
        utils.validate_type(
            self.semantics, "semantics", IntervalSemantics, _ERROR_PREFIX
        )
        utils.validate_type(
            self.config, "config", IntervalsCleanerConfig, _ERROR_PREFIX
        )
