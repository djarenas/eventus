"""
events_merge_config.py
EventsMergeConfig — the rules for merging events on the same date.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from eventus.cleaners.configs.merge_config_base import MergeConfig

_ERROR_PREFIX = "[EventsMergeConfig] Error"


@dataclass(kw_only=True)
class EventsMergeConfig(MergeConfig):
    """
    I am the rules for merging events on the same date into one, such as
    two ED visits of a patient on the same day.

    For now, only events on the same date are merged. A later version will
    have something like the meaningful_gap_days of IntervalsMergeConfig,
    for events that are very close in time. This matters most for
    engineering data: two events 2 microseconds apart are probably the
    same one, within the precision of the measurement.

    I hold no data and merge nothing; I tell the cleaner class how to do it.

    Every argument must be named.

    The parent constructor checks for:
      1) descriptor_cols that are a dictionary, with rules that exist,
      2) a keep_original_rows that is True or False.
    This level's constructor checks for nothing else.

    Parameters
    ----------
    descriptor_cols : dict[str, str]
        How to combine each descriptor column of the semantics, e.g.
        {'wait_time_mins': 'median'}. Default: no rules.
            For category columns: 'sequence' or 'unique'
            For numeric columns:  'mean', 'median', 'min', or 'max'
        A column with no rule here is a 'sequence', even if it is numeric:
        waits of 20 and 30 minutes become the text '20 | 30'.

    keep_original_rows : bool
        Add the column original_rows to the clean data. It lists the rows
        of the raw data that went into each one, e.g. '0 | 1 | 2'. The
        first row of the raw data is 0. Default False.

    Example YAML
    ------------
    In the YAML of the cleaner config:

    merge_config:
      descriptor_cols:
        triage_level:   unique
        wait_time_mins: median
      keep_original_rows: true

    Examples
    --------
    >>> EventsMergeConfig(descriptor_cols={"wait_time_mins": "median"})
    EventsMergeConfig(
      descriptor_cols     : {'wait_time_mins': 'median'}
      keep_original_rows  : False
    )
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from MergeConfig
    descriptor_cols:    dict[str, str] = field(default_factory=dict)
    keep_original_rows: bool           = False

    # Populated at this level: none

    def __post_init__(self) -> None:
        # Parent constructor: the rules, and keep_original_rows
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
