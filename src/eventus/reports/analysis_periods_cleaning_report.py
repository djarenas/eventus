"""
analysis_periods_cleaning_report.py
AnalysisPeriodsCleaningReport — what an AnalysisPeriodsCleaner did, step by
step.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.__about__ import __version__
from eventus.cleaners.configs.analysis_periods_cleaner_config import (
    AnalysisPeriodsCleanerConfig
)
import eventus.contracts as contracts
from eventus.reports.cleaning_step_base import CleaningStep
from eventus.reports.intervals_cleaning_report import (
    IntervalsCleaningReport
)
from eventus.semantics.analysis_period_semantics import AnalysisPeriodSemantics
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[AnalysisPeriodsCleaningReport] Error"


@dataclass(frozen=True, kw_only=True)
class AnalysisPeriodsCleaningReport(IntervalsCleaningReport):
    """
    I am a record of how analysis periods were cleaned: the rules, what each
    step did, and how many rows and entities are left.

    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    semantics : AnalysisPeriodSemantics
        What the columns of the cleaned data mean.

    config : AnalysisPeriodsCleanerConfig
        The rules that the cleaner followed.

    steps : list[CleaningStep]
        What the cleaner did, in order. Each must start with the rows and
        entities that the last one ended with.

    eventus_version : str
        The version of eventus that cleaned the data. By default, this
        one.

    Examples
    --------
    >>> from eventus import AnalysisPeriodsCleanerConfig
    >>> from eventus import AnalysisPeriodSemantics
    >>> from eventus.reports import RejectionStep
    >>> report = AnalysisPeriodsCleaningReport(
    ...     semantics=AnalysisPeriodSemantics(
    ...         identity="medicaid_2022",
    ...         entity_id_col="patient_id",
    ...         entity_name="patients",
    ...         start_time_col="enrolled",
    ...         end_time_col="left",
    ...     ),
    ...     config=AnalysisPeriodsCleanerConfig(several_periods="longest"),
    ...     steps=[
    ...         RejectionStep(
    ...             name="one_period_per_entity",
    ...             n_rows_in=25,
    ...             n_rows_out=20,
    ...             n_entities_in=20,
    ...             n_entities_out=20,
    ...             reasons={"not_the_longest_period": 5},
    ...             settings={"several_periods": "longest"},
    ...         ),
    ...     ],
    ... )
    >>> report.print_report()
    Analysis periods cleaning report: medicaid_2022
    <BLANKLINE>
    raw data: 25 rows, 20 patients
    <BLANKLINE>
    one_period_per_entity
      rule: several_periods = longest
      rejected: 5 rows (20.0% of raw data)
        not_the_longest_period: 5
      left: 20 rows, 20 patients
    <BLANKLINE>
    clean data: 20 rows (80.0% of raw data), 20 patients
    total: 5 rejected, 0 changed, 0 merged
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleaningReport and IntervalsCleaningReport
    semantics:       AnalysisPeriodSemantics
    config:          AnalysisPeriodsCleanerConfig
    steps:           tuple[CleaningStep, ...]
    eventus_version: str = __version__

    # Populated at this level: none

    # What was cleaned
    KIND = "analysis periods"

    # The cleaning steps allowed for analysis periods
    STEP_NAMES = contracts.ANALYSIS_PERIODS_CLEANING_STEPS

    def __post_init__(self) -> None:
        # Parent constructor: semantics, config, steps, and version
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics and the config are for analysis periods
        utils.validate_type(
            self.semantics,
            "semantics",
            AnalysisPeriodSemantics,
            _ERROR_PREFIX,
        )
        utils.validate_type(
            self.config,
            "config",
            AnalysisPeriodsCleanerConfig,
            _ERROR_PREFIX,
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
