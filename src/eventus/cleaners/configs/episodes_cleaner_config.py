"""
episodes_cleaner_config.py
Configuration dataclass for EpisodesCleaner.
Controls what counts as a valid row for a given dataset.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.cleaners.configs.intervals_cleaner_config import (
    IntervalsCleanerConfig
)
from eventus.cleaners.configs.intervals_merge_config import (
    IntervalsMergeConfig
)

_ERROR_PREFIX = "[EpisodesCleanerConfig] Error"


@dataclass(kw_only=True)
class EpisodesCleanerConfig(IntervalsCleanerConfig):
    """
    I am a reproducible set of rules for what counts as a valid episode
    row. I am consumed by a cleaner object to produce validated data and
    detailed report objects.

    I can be built from a YAML file and saved back to one.

    Every argument must be named.

    The constructor of CleanerConfig checks for:
      1) an input_date_format with a year, a month, and a day, if given,
      2) missing_names that are a list of text or numbers, if given,
      3) drop_columns_not_in_semantics and drop_duplicate_rows that are
         True or False,
      4) date limits that are dates, with the floor before the ceiling,
      5) a merge_config of the right class, if given.
    The constructor of IntervalsCleanerConfig checks for:
      1) a coalesce_dates that is True or False,
      2) a causality_errors that is 'reject' or 'swap'.
    This level's constructor checks for nothing else.

    Parameters
    ----------
    input_date_format : str | None
        How the raw data writes its dates, e.g. '%m/%d/%Y'. It must have a
        year, a month, and a day. None (default): as in DATE_FORMATS, e.g.
        2010-01-31.

    missing_names : list | None
        How the raw data writes a missing value, e.g. ['N/A', -99]. They
        must match exactly, except for spaces around them. Empty text is
        always missing. None (default): only empty text.

    coalesce_dates : bool
        If a row is missing start OR end (but not both), fill the missing
        value from the other. If False (default), rows missing either
        date are rejected. Either way recorded in the quality report.

    causality_errors : str
        What to do when end date is before start date.
        "reject" (default) — reject the row.
        "swap"             — swap start and end dates and keep the row.

    drop_columns_not_in_semantics : bool
        Drop the columns that the semantics does not mention. Default
        True. If False they are kept, but then the rows cannot be merged:
        there are no rules for those columns.

    drop_duplicate_rows : bool
        Remove rows identical across entity_id, start, and end.
        Default True.

    merge_config : IntervalsMergeConfig | None
        Merge overlapping or adjacent intervals after all other cleaning.
        None (default)       — no merging.
        IntervalsMergeConfig — merge with the declared rules.

    date_floor : str
        Reject rows with start date before this date. Default "1920-01-01".

    date_ceiling : str
        Reject rows with end date after this date. Default "2100-01-01".

    Example YAML
    ------------
    input_date_format:   "%m/%d/%Y"
    missing_names:       ["N/A", -99]
    coalesce_dates:      false
    causality_errors:    reject
    drop_columns_not_in_semantics: true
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
    missing_names:       list | None        = None
    drop_columns_not_in_semantics: bool = True
    drop_duplicate_rows: bool               = True
    date_floor:          str                = "1920-01-01"
    date_ceiling:        str                = "2100-01-01"
    merge_config:        IntervalsMergeConfig | None = None

    # Inherited from IntervalsCleanerConfig
    coalesce_dates:      bool               = False
    causality_errors:    str                = "reject"

    # Populated at this level: none

    def __post_init__(self) -> None:
        # Parent constructor: date format, missing names, date limits,
        # duplicates, missing dates, causality, and the type of merge_config
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
