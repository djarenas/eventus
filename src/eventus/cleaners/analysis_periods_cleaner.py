"""
analysis_periods_cleaner.py
AnalysisPeriodsCleaner — transparent, auditable cleaning of raw analysis
periods.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from eventus.semantics.analysis_period_semantics import AnalysisPeriodSemantics
from eventus.data_objects.analysis_periods import AnalysisPeriods
from eventus.cleaners.configs.analysis_periods_cleaner_config import (
    AnalysisPeriodsCleanerConfig
)
from eventus.cleaners.intervals_cleaner import IntervalsCleaner
from eventus.cleaners.tracked_rows import TrackedRows
import eventus.cleaners.merge_utils as merge_utils
import eventus.cleaners.periods_utils as periods_utils
from eventus.reports.analysis_periods_cleaning_report import (
    AnalysisPeriodsCleaningReport
)

_ERROR_PREFIX = "[AnalysisPeriodsCleaner] Error"


class AnalysisPeriodsCleaner(IntervalsCleaner):
    """
    I am a transparent, auditable pipeline that cleans raw analysis periods.
    I record every decision I make. I enforce the rule that, at the end,
    each entity has only one period.

    I am for periods that are already in the data, such as the dates of
    insurance coverage. To build them from dates, ages, events, or episodes,
    use the construct_from_ methods of AnalysisPeriods.

    The constructor of Cleaner checks for:
      1) a DataFrame,
      2) an AnalysisPeriodSemantics and an AnalysisPeriodsCleanerConfig,
      3) the entity, start, and end columns,
      4) a merge_config that fits the semantics, if given,
      5) a rule to merge every column that is kept.
    The constructor of IntervalsCleaner checks for nothing else.
    This level's constructor checks for:
      1) a rule to merge every column that is kept, also if
         several_periods is 'first_to_last'.

    Parameters
    ----------
    data : pd.DataFrame
        The raw data. I keep my own copy, and never change it.

    semantics : AnalysisPeriodSemantics
        What the columns of data mean.

    config : AnalysisPeriodsCleanerConfig | None
        The rules to follow. If None, the default ones.

    Examples
    --------
    >>> import pandas as pd
    >>> from eventus import AnalysisPeriodsCleaner, AnalysisPeriodSemantics
    >>> from eventus import AnalysisPeriodsCleanerConfig
    >>> raw_df = pd.DataFrame(
    ...     {
    ...         "patient_id": [1, 1, 2],
    ...         "enrolled":   ["2022-01-01", "2022-06-01", "2022-01-01"],
    ...         "left":       ["2022-03-31", "2022-12-31", "2022-12-31"],
    ...     }
    ... )
    >>> semantics = AnalysisPeriodSemantics(
    ...     identity="medicaid_2022",
    ...     entity_id_col="patient_id",
    ...     start_time_col="enrolled",
    ...     end_time_col="left",
    ... )
    >>> config = AnalysisPeriodsCleanerConfig(several_periods="longest")
    >>> cleaner = AnalysisPeriodsCleaner(raw_df, semantics, config)
    >>> periods = cleaner.clean()
    >>> len(periods)
    2
    >>> cleaner.get_rejected_rows()["cleaning_reason"].tolist()
    ['not_the_longest_period']
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Cleaner and IntervalsCleaner
    data:      pd.DataFrame                  # the raw data, never changed
    semantics: AnalysisPeriodSemantics       # column mappings
    config:    AnalysisPeriodsCleanerConfig  # the rules
    has_run:   bool                          # True once clean() has finished
    report:    AnalysisPeriodsCleaningReport | None  # None until then
    log:       pd.DataFrame | None                   # None until then

    # Populated at this level: none

    # The classes I work with
    SEMANTICS   = AnalysisPeriodSemantics
    CONFIG      = AnalysisPeriodsCleanerConfig
    REPORT      = AnalysisPeriodsCleaningReport
    DATA_OBJECT = AnalysisPeriods  # what clean() returns

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: AnalysisPeriodSemantics,
        config:    AnalysisPeriodsCleanerConfig | None = None
    ) -> None:
        # Parent constructor: DataFrame, semantics, config, columns, and the
        # rules for merging
        try:
            super().__init__(data, semantics, config)
            # this option merges rows too, even with no merge_config
            if self.config.several_periods == "first_to_last":
                self._validate_every_column_can_merge()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

    # ── Cleaning ──────────────────────────────────────────────────────────

    def clean(self) -> AnalysisPeriods:
        """
        Run the cleaning steps, in order, and return the clean data.

        As in my parent, but raises an error if no rows are left: there are
        no AnalysisPeriods without at least one entity. The report and the
        log are there to see why.
        """
        periods = super().clean()
        if len(periods) == 0:
            raise ValueError(
                f"{_ERROR_PREFIX}: no periods are left after cleaning. See "
                f"why with .print_report()"
            )
        periods.how_built = "cleaned from raw data"
        return periods

    # ── The other abstract methods the parent asked for ───────────────────

    def list_steps(self) -> list[Callable[[TrackedRows], None]]:
        """List the cleaning steps for analysis periods, in order."""
        return [
            self._replace_missing_names,
            self._reject_missing_entity_ids,
            self._read_dates,
            self._fill_missing_date,
            self._reject_missing_dates,
            self._fix_causality_errors,
            self._reject_outside_date_limits,
            self._drop_columns_not_in_semantics,
            self._reject_duplicates,
            self._merge_close_in_time,
            self._leave_one_period_per_entity
        ]

    def __repr__(self) -> str:
        return self._format_repr()

    # ── Helpers: the cleaning step that only I have ───────────────────────

    def _leave_one_period_per_entity(self, rows: TrackedRows) -> None:
        """
        Reject periods, or make them one, so that no entity has more than
        one; as guided by the several_periods of the cleaner config.
        """
        several_periods = self.config.several_periods
        settings        = {"several_periods": several_periods}

        if several_periods != "first_to_last":
            rows.reject(
                "one_period_per_entity",
                periods_utils.find_periods_to_reject(
                    rows.data, self.semantics, several_periods
                ),
                settings
            )
            return

        merge_config = self.config.merge_config
        data   = merge_utils.sort_by_start(rows.data, self.semantics)
        merged = periods_utils.find_first_to_last(data, self.semantics)
        combined = merge_utils.combine_rows(
            data,
            merged,
            self.semantics,
            rules={},  # analysis periods have no descriptor columns
            keep_original_rows=(
                merge_config is not None and merge_config.keep_original_rows
            )
        )
        rows.merge("one_period_per_entity", combined, merged, settings)
