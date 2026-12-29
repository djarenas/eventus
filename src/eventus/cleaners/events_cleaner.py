"""
events_cleaner.py
EventsCleaner — transparent, auditable cleaning of raw event data.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from eventus.semantics.event_semantics import EventSemantics
from eventus.data_objects.events import Events
import eventus.cleaners.merge_utils as merge_utils
from eventus.cleaners.cleaner_base import Cleaner
from eventus.cleaners.configs.events_cleaner_config import (
    EventsCleanerConfig
)
from eventus.cleaners.tracked_rows import TrackedRows
from eventus.reports.events_cleaning_report import EventsCleaningReport

_ERROR_PREFIX = "[EventsCleaner] Error"


class EventsCleaner(Cleaner):
    """
    I am a transparent, auditable pipeline that cleans raw event data and
    records every decision I make.

    The parent constructor checks for:
      1) a DataFrame,
      2) an EventSemantics and an EventsCleanerConfig,
      3) the entity, date, defining, and descriptor columns.
    This level's constructor checks for:
      1) a consolidate_config that fits the semantics, if given,
      2) a rule to merge every column that is kept.

    Parameters
    ----------
    data : pd.DataFrame
        The raw data. I keep my own copy, and never change it.

    semantics : EventSemantics
        What the columns of data mean.

    config : EventsCleanerConfig | None
        The rules to follow. If None, the default ones.

    Examples
    --------
    >>> import pandas as pd
    >>> from eventus import EventsCleaner, EventSemantics
    >>> raw_df = pd.DataFrame(
    ...     {
    ...         "patient_id": [1, 1, None],
    ...         "visit_date": ["2022-01-01", None, "2022-02-09"],
    ...     }
    ... )
    >>> semantics = EventSemantics(
    ...     identity="ed_visit",
    ...     entity_id_col="patient_id",
    ...     date_col="visit_date",
    ... )
    >>> cleaner = EventsCleaner(raw_df, semantics)
    >>> visits = cleaner.clean()
    >>> len(visits)
    1
    >>> cleaner.get_report().n_rows_rejected
    2
    >>> cleaner.get_rejected_rows()["cleaning_reason"].tolist()
    ['null_entity_id', 'null_date']
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Cleaner
    data:      pd.DataFrame         # the raw data, never changed
    semantics: EventSemantics       # column mappings
    config:    EventsCleanerConfig  # the rules
    has_run:   bool                 # True once clean() has finished
    report:    EventsCleaningReport | None  # None until then
    log:       pd.DataFrame | None          # None until then

    # Populated at this level: none

    # The classes I work with
    SEMANTICS   = EventSemantics
    CONFIG      = EventsCleanerConfig
    REPORT      = EventsCleaningReport
    DATA_OBJECT = Events  # what clean() returns

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: EventSemantics,
        config:    EventsCleanerConfig | None = None
    ) -> None:
        # Parent constructor: DataFrame, semantics, config, and columns
        try:
            super().__init__(data, semantics, config)
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the rules for merging are about columns in the semantics, and no
        # column is left without one
        if self.config.consolidate_config is not None:
            try:
                self.config.consolidate_config.validate_against_semantics(
                    also_defined_by=semantics.also_defined_by or [],
                    descriptor_cols=semantics.descriptor_cols or {}
                )
                self._validate_every_column_can_merge()
            except ValueError as e:
                raise ValueError(f"{_ERROR_PREFIX}: {e}") from e

    # ── The abstract methods the parent asked for ─────────────────────────

    def get_date_columns(self) -> dict[str, str]:
        """Return the date column, by the name in a reason."""
        return {"date": self.semantics.date_col}

    def list_steps(self) -> list[Callable[[TrackedRows], None]]:
        """List the cleaning steps for events, in order."""
        return [
            self._replace_missing_names,
            self._read_numbers,
            self._reject_missing_entity_ids,
            self._read_dates,
            self._reject_missing_dates,
            self._reject_outside_date_limits,
            self._drop_columns_not_in_semantics,
            self._reject_duplicates,
            self._merge_same_date
        ]

    def __repr__(self) -> str:
        return self._format_repr()

    # ── Helpers: the cleaning step that only events have ──────────────────

    def _merge_same_date(self, rows: TrackedRows) -> None:
        """
        Merge events on the same date into one.

        If the cleaner config has no consolidate_config, I do nothing.
        """
        consolidate_config = self.config.consolidate_config
        if consolidate_config is None:
            return
        merged   = merge_utils.find_same_date(rows.data, self.semantics)
        combined = merge_utils.combine_rows(
            rows.data,
            merged,
            self.semantics,
            consolidate_config.descriptor_cols,
            consolidate_config.keep_original_rows
        )
        rows.merge(
            "same_date",
            combined,
            merged,
            incomplete_by_column=merge_utils.count_incomplete(
                rows.data, merged, self.semantics
            )
        )
