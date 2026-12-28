"""
episodes_cleaner_config.py
Configuration dataclass for EpisodesCleaner.
Controls what counts as a valid row for a given dataset.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.cleaners.configs.intervals_cleaner_config import (
    IntervalsCleanerConfig,
)
from eventus.cleaners.configs.merge_config import MergeConfig

_ERROR_PREFIX = "[EpisodesCleanerConfig] Error"


@dataclass(kw_only=True)
class EpisodesCleanerConfig(IntervalsCleanerConfig):
    """
    I am a reproducible set of rules for what counts as a valid episode
    row. I can be built from a YAML file and saved back to one.
    Every argument must be named.

    The parent constructors check for:
      1) an input_date_format with a year, a month, and a day, if given,
      2) a drop_duplicate_rows that is True or False,
      3) date limits that are dates, with the floor before the ceiling,
      4) a merge_config of the right class, if given,
      5) a coalesce_dates that is True or False,
      6) a causality_errors that is 'reject' or 'swap'.
    This level's constructor checks for nothing else.

    Parameters
    ----------
    input_date_format : str | None
        How the raw data writes its dates, e.g. '%m/%d/%Y'. It must have a
        year, a month, and a day. None (default): as in DATE_FORMATS, e.g.
        2010-01-31. Not used yet.

    coalesce_dates : bool
        If a row is missing start OR end (but not both), fill the missing
        value from the other. If False (default), rows missing either
        date are rejected. Either way recorded in the quality report.

    causality_errors : str
        What to do when end date is before start date.
        "reject" (default) — reject the row.
        "swap"             — swap start and end dates and keep the row.

    drop_duplicate_rows : bool
        Remove rows identical across entity_id, start, and end.
        Default True.

    merge_config : MergeConfig | None
        Merge overlapping or adjacent intervals after all other cleaning.
        None (default) — no merging.
        MergeConfig    — merge with the declared rules.

    date_floor : str
        Reject rows with start date before this date. Default "1920-01-01".

    date_ceiling : str
        Reject rows with end date after this date. Default "2100-01-01".

    Example YAML
    ------------
    input_date_format:   "%m/%d/%Y"
    coalesce_dates:      false
    causality_errors:    reject
    drop_duplicate_rows: true
    date_floor:          "1920-01-01"
    date_ceiling:        "2100-01-01"

    merge_config:
      meaningful_gap_days: 1
      descriptor_cols:
        icd10_condition:  unique
        bmi_at_admission: median
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleanerConfig
    input_date_format:   str | None         = None
    drop_duplicate_rows: bool               = True
    date_floor:          str                = "1920-01-01"
    date_ceiling:        str                = "2100-01-01"

    # Inherited from IntervalsCleanerConfig
    coalesce_dates:      bool               = False
    causality_errors:    str                = "reject"

    # Populated at this level
    merge_config:        MergeConfig | None = None

    # The field that is a config itself
    NESTED_CONFIGS = {"merge_config": MergeConfig}

    def __post_init__(self) -> None:
        # Parent constructor: date format, date limits, duplicates, missing
        # dates, causality, and the type of merge_config
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
