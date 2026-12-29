"""
intervals_cleaner.py
IntervalsCleaner — the parent of cleaners for data with a start and an
end.
"""
from __future__ import annotations

import pandas as pd

from eventus.semantics.interval_semantics import IntervalSemantics
from eventus.data_objects.intervals import Intervals
import eventus.cleaners.merge_utils as merge_utils
from eventus.cleaners.cleaner_base import Cleaner
from eventus.cleaners.configs.intervals_cleaner_config import (
    IntervalsCleanerConfig
)
from eventus.cleaners.tracked_rows import TrackedRows
from eventus.reports.intervals_cleaning_report import (
    IntervalsCleaningReport
)

_ERROR_PREFIX = "[IntervalsCleaner] Error"


class IntervalsCleaner(Cleaner):
    """
    I am what the cleaners for data with a start and an end have in
    common. Cleaning steps for:
      1) one_date_missing: fill a missing date from the other one,
      2) causality: reject or swap when the end is before the start,
      3) close_in_time: merge those that overlap or almost touch.

    I am never created directly. A child says which steps it has and in
    what order, adds its own, and has its own __repr__.

    The parent constructor checks for:
      1) a DataFrame,
      2) the semantics and the config of my child,
      3) the entity, start, end, defining, and descriptor columns.
    This level's constructor checks for:
      1) a merge_config that fits the semantics, if given,
      2) a rule to merge every column that is kept.

    Parameters
    ----------
    data : pd.DataFrame
        The raw data. I keep my own copy, and never change it.

    semantics : IntervalSemantics
        What the columns of data mean.

    config : IntervalsCleanerConfig | None
        The rules to follow. If None, the default ones.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Cleaner
    data:      pd.DataFrame            # the raw data, never changed
    semantics: IntervalSemantics       # column mappings
    config:    IntervalsCleanerConfig  # the rules
    has_run:   bool                    # True once clean() has finished
    report:    IntervalsCleaningReport | None  # None until then
    log:       pd.DataFrame | None             # None until then

    # Populated at this level: none

    # The classes I work with. Each child has its own.
    SEMANTICS   = IntervalSemantics
    CONFIG      = IntervalsCleanerConfig
    REPORT      = IntervalsCleaningReport
    DATA_OBJECT = Intervals  # what clean() returns

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: IntervalSemantics,
        config:    IntervalsCleanerConfig | None = None
    ) -> None:
        # Parent constructor: DataFrame, semantics, config, and columns
        try:
            super().__init__(data, semantics, config)
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the rules for merging are about columns in the semantics, and no
        # column is left without one
        if self.config.merge_config is not None:
            try:
                self.config.merge_config.validate_against_semantics(
                    also_defined_by=semantics.also_defined_by or [],
                    descriptor_cols=semantics.descriptor_cols or {}
                )
                self._validate_every_column_can_merge()
            except ValueError as e:
                raise ValueError(f"{_ERROR_PREFIX}: {e}") from e

    # ── One abstract method the parent asked for ──────────────────────────

    def get_date_columns(self) -> dict[str, str]:
        """Return the start and end columns, by the name in a reason."""
        return {
            "start_date": self.semantics.start_time_col,
            "end_date":   self.semantics.end_time_col
        }

    # ── Helpers: cleaning steps for data with a start and an end ──────────

    def _fill_missing_date(self, rows: TrackedRows) -> None:
        """
        If only one date is missing, fill it from the other one.

        If the cleaner config has no coalesce_dates, I do nothing; those
        rows are rejected with the other missing dates.
        """
        if not self.config.coalesce_dates:
            return
        start_col = self.semantics.start_time_col
        end_col   = self.semantics.end_time_col
        start     = rows.data[start_col]
        end       = rows.data[end_col]
        rows.change(
            "one_date_missing",
            {
                "start_coalesced_from_end": start.isna() & end.notna(),
                "end_coalesced_from_start": end.isna() & start.notna()
            },
            rows.data.assign(
                **{start_col: start.fillna(end), end_col: end.fillna(start)}
            ),
            {"coalesce_dates": True}
        )

    def _fix_causality_errors(self, rows: TrackedRows) -> None:
        """
        Reject rows that end before they start, or swap their dates; as
        guided by the cleaner config.
        """
        start_col = self.semantics.start_time_col
        end_col   = self.semantics.end_time_col
        start     = rows.data[start_col]
        end       = rows.data[end_col]
        backwards = end < start
        settings  = {"causality_errors": self.config.causality_errors}

        if self.config.causality_errors == "reject":
            rows.reject(
                "causality",
                {"end_before_start_rejected": backwards},
                settings
            )
            return
        rows.change(
            "causality",
            {"end_before_start_swapped": backwards},
            rows.data.assign(
                **{
                    start_col: start.mask(backwards, end),
                    end_col:   end.mask(backwards, start)
                }
            ),
            settings
        )

    def _merge_close_in_time(self, rows: TrackedRows) -> None:
        """
        Merge rows that overlap, or almost touch, into one.

        If the cleaner config has no merge_config, I do nothing.
        """
        merge_config = self.config.merge_config
        if merge_config is None:
            return
        data   = merge_utils.sort_by_start(rows.data, self.semantics)
        merged = merge_utils.find_close_in_time(
            data, self.semantics, merge_config.meaningful_gap_days
        )
        combined = merge_utils.combine_rows(
            data,
            merged,
            self.semantics,
            merge_config.descriptor_cols,
            merge_config.keep_original_rows
        )
        rows.merge(
            "close_in_time",
            combined,
            merged,
            {"meaningful_gap_days": merge_config.meaningful_gap_days},
            merge_utils.count_incomplete(data, merged, self.semantics)
        )
