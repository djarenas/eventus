"""
episodes_cleaner.py
EpisodesCleaner — transparent, auditable cleaning of raw episode data.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from eventus.semantics.episode_semantics import EpisodeSemantics
from eventus.data_objects.episodes import Episodes
from eventus.cleaners.configs.episodes_cleaner_config import (
    EpisodesCleanerConfig
)
from eventus.cleaners.intervals_cleaner import IntervalsCleaner
from eventus.cleaners.tracked_rows import TrackedRows
from eventus.reports.episodes_cleaning_report import EpisodesCleaningReport

_ERROR_PREFIX = "[EpisodesCleaner] Error"


class EpisodesCleaner(IntervalsCleaner):
    """
    I am a transparent, auditable pipeline that cleans raw episode data
    and records every decision I make.

    The constructor of Cleaner checks for:
      1) a DataFrame,
      2) an EpisodeSemantics and an EpisodesCleanerConfig,
      3) the entity, start, end, defining, and descriptor columns,
      4) a merge_config that fits the semantics, if given,
      5) a rule to merge every column that is kept.
    The constructor of IntervalsCleaner checks for nothing else.
    This level's constructor checks for nothing else.

    Parameters
    ----------
    data : pd.DataFrame
        The raw data. I keep my own copy, and never change it.

    semantics : EpisodeSemantics
        What the columns of data mean.

    config : EpisodesCleanerConfig | None
        The rules to follow. If None, the default ones.

    Examples
    --------
    >>> import pandas as pd
    >>> from eventus import EpisodesCleaner, EpisodeSemantics
    >>> raw_df = pd.DataFrame(
    ...     {
    ...         "patient_id": [1, 1, 2],
    ...         "admitted":   ["2022-01-01", "2022-03-01", "2022-02-09"],
    ...         "discharged": ["2022-01-05", None, "2022-02-03"],
    ...     }
    ... )
    >>> semantics = EpisodeSemantics(
    ...     identity="stay",
    ...     entity_id_col="patient_id",
    ...     start_time_col="admitted",
    ...     end_time_col="discharged",
    ... )
    >>> cleaner = EpisodesCleaner(raw_df, semantics)
    >>> stays = cleaner.clean()
    >>> len(stays)
    1
    >>> cleaner.get_report().n_rows_rejected
    2
    >>> cleaner.get_rejected_rows()["cleaning_reason"].tolist()
    ['null_end_date', 'end_before_start_rejected']
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Cleaner and IntervalsCleaner
    data:      pd.DataFrame           # the raw data, never changed
    semantics: EpisodeSemantics       # column mappings
    config:    EpisodesCleanerConfig  # the rules
    has_run:   bool                   # True once clean() has finished
    report:    EpisodesCleaningReport | None  # None until then
    log:       pd.DataFrame | None            # None until then

    # Populated at this level: none

    # The classes I work with
    SEMANTICS   = EpisodeSemantics
    CONFIG      = EpisodesCleanerConfig
    REPORT      = EpisodesCleaningReport
    DATA_OBJECT = Episodes  # what clean() returns

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: EpisodeSemantics,
        config:    EpisodesCleanerConfig | None = None
    ) -> None:
        # Parent constructor: DataFrame, semantics, config, columns, and the
        # rules for merging
        try:
            super().__init__(data, semantics, config)
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

    # ── The other abstract methods the parent asked for ───────────────────

    def list_steps(self) -> list[Callable[[TrackedRows], None]]:
        """List the cleaning steps for episodes, in order."""
        return [
            self._replace_missing_names,
            self._read_numbers,
            self._reject_missing_entity_ids,
            self._read_dates,
            self._fill_missing_date,
            self._reject_missing_dates,
            self._fix_causality_errors,
            self._reject_outside_date_limits,
            self._drop_columns_not_in_semantics,
            self._reject_duplicates,
            self._merge_close_in_time
        ]

    def __repr__(self) -> str:
        return self._format_repr()
