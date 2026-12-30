"""
intervals_cleaner_config.py
IntervalsCleanerConfig — the parent of EpisodesCleanerConfig and
AnalysisPeriodsCleanerConfig.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
from eventus.cleaners.configs.intervals_merge_config import (
    IntervalsMergeConfig
)

_ERROR_PREFIX = "[IntervalsCleanerConfig] Error"

# What can be done with an interval that ends before it starts
_CAUSALITY_ERRORS = ("reject", "swap")


@dataclass(kw_only=True)
class IntervalsCleanerConfig(CleanerConfig):
    """
    I am what the cleaner configs of everything with a start and an end
    have in common: the rules about the two dates.

    I hold no data and clean nothing; I tell the cleaner class how to do it.

    The parent constructor checks for:
      1) an input_date_format with a year, a month, and a day, if given,
      2) missing_names that are a list of text or numbers, if given,
      3) drop_columns_not_in_semantics and drop_duplicate_rows that are
         True or False,
      4) date limits that are dates, with the floor before the ceiling,
      5) a merge_config of the right class, if given.
    This level's constructor checks for:
      1) a coalesce_dates that is True or False,
      2) a causality_errors that is 'reject' or 'swap'.

    I am never created directly. A child adds its own rules as dataclass
    fields, checks them, and has its own __repr__.

    In construction, every argument must be named.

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

    drop_columns_not_in_semantics : bool
        Drop the columns that the semantics does not mention. Default
        True. If False they are kept, but then the rows cannot be merged:
        there are no rules for those columns.

    drop_duplicate_rows : bool
        Reject repeated rows. Default True.

    date_floor : str
        Reject rows before this date. Default '1920-01-01'.

    date_ceiling : str
        Reject rows after this date. Default '2100-01-01'.

    coalesce_dates : bool
        What to do when only the start or only the end is missing. True:
        fill it in from the other one. False (default): reject the row.

    causality_errors : str
        What to do when the end is before the start. 'reject' (default):
        reject the row. 'swap': swap the two dates and keep the row.

    merge_config : IntervalsMergeConfig | None
        How to merge intervals that overlap or almost touch, after all
        other cleaning. None (default): do not merge.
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

    # Populated at this level
    coalesce_dates:      bool               = False
    causality_errors:    str                = "reject"

    # The field that is a config itself
    NESTED_CONFIGS = {"merge_config": IntervalsMergeConfig}

    def __post_init__(self) -> None:
        # Check no one built an object from this abstract class
        if type(self) is IntervalsCleanerConfig:
            raise TypeError(
                f"{_ERROR_PREFIX}: IntervalsCleanerConfig is a parent "
                f"class. Use EpisodesCleanerConfig or "
                f"AnalysisPeriodsCleanerConfig."
            )
        # Parent constructor: date format, missing names, date limits,
        # duplicates, and the type of merge_config
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # filling in a missing date is on or off
        self._validate_true_or_false("coalesce_dates", _ERROR_PREFIX)

        # we know what to do with causality errors
        if self.causality_errors not in _CAUSALITY_ERRORS:
            raise ValueError(
                f"{_ERROR_PREFIX}: 'causality_errors' must be one of "
                f"{list(_CAUSALITY_ERRORS)}, got {self.causality_errors!r}"
            )
