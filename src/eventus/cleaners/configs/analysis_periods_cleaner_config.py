"""
analysis_periods_cleaner_config.py
AnalysisPeriodsCleanerConfig — the rules for cleaning analysis periods.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.cleaners.configs.intervals_cleaner_config import (
    IntervalsCleanerConfig
)
from eventus.cleaners.configs.intervals_merge_config import (
    IntervalsMergeConfig
)

_ERROR_PREFIX = "[AnalysisPeriodsCleanerConfig] Error"

# What can be done with an entity that has more than one period
_SEVERAL_PERIODS = ("reject", "first", "last", "longest", "first_to_last")


@dataclass(kw_only=True)
class AnalysisPeriodsCleanerConfig(IntervalsCleanerConfig):
    """
    I am a reproducible set of rules for what counts as a valid analysis
    period, and for how the cleaner should build an AnalysisPeriods object.
    I also hold rules on what to do if the input data has more than one
    entry for the same entity.

    I hold no data and clean nothing; I tell the cleaner class how to do it.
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
    This level's constructor checks for:
      1) a several_periods that is 'reject', 'first', 'last', 'longest',
         or 'first_to_last'.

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

    merge_config : IntervalsMergeConfig | None
        How to merge periods that overlap or almost touch, after all other
        cleaning. None (default): do not merge.

    coalesce_dates : bool
        What to do when only the start or only the end is missing. True:
        fill it in from the other one. False (default): reject the row.

    causality_errors : str
        What to do when the end is before the start. 'reject' (default):
        reject the row. 'swap': swap the two dates and keep the row.

    several_periods : str
        What to do when, after all of the above, an entity still has more
        than one period. For example, from January to March, and from June
        to December:
            'reject' (default): reject them all. The entity is lost.
            'first': keep the one that starts first, January to March.
            'last': keep the one that starts last, June to December.
            'longest': keep the longest, June to December. If two are as
                long, the first of them.
            'first_to_last': make them one, from the first start to the
                last end, January to December. April and May now count,
                even if there is no data for them.

    Example YAML
    ------------
    input_date_format:   "%m/%d/%Y"
    missing_names:       ["N/A", -99]
    drop_columns_not_in_semantics: true
    drop_duplicate_rows: true
    date_floor:          "1920-01-01"
    date_ceiling:        "2100-01-01"
    coalesce_dates:      false
    causality_errors:    reject
    several_periods:     longest

    merge_config:
      meaningful_gap_days: 1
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

    # Populated at this level
    several_periods:     str                = "reject"

    def __post_init__(self) -> None:
        # Parent constructor: date format, missing names, date limits,
        # duplicates, missing dates, causality, and the type of merge_config
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # we know what to do with several periods
        if self.several_periods not in _SEVERAL_PERIODS:
            raise ValueError(
                f"{_ERROR_PREFIX}: 'several_periods' must be one of "
                f"{list(_SEVERAL_PERIODS)}, got {self.several_periods!r}"
            )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
