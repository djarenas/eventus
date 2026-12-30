"""
intervals_merge_config.py
IntervalsMergeConfig — the rules for merging data with a start and an end.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from eventus.cleaners.configs.merge_config_base import MergeConfig

_ERROR_PREFIX = "[IntervalsMergeConfig] Error"


@dataclass(kw_only=True)
class IntervalsMergeConfig(MergeConfig):
    """
    I am the rules for merging rows with a start and an end, such as two
    hospitalizations that overlap, or that are one day apart.

    I hold no data and merge nothing; I tell the cleaner class how to do it.

    Every argument must be named.

    The parent constructor checks for:
      1) descriptor_cols that are a dictionary, with rules that exist,
      2) a keep_original_rows that is True or False.
    This level's constructor checks for:
      1) a meaningful_gap_days that is a whole number, zero or more.

    Parameters
    ----------
    meaningful_gap_days : int
        Rows are merged if the next one starts up to this many days after
        the last one ends.
            0: only if they overlap, or one starts the day the other ends.
            1: also if one starts the day after the other ends, e.g.
               discharged on Monday and admitted on Tuesday.

    descriptor_cols : dict[str, str]
        How to combine each descriptor column of the semantics, e.g.
        {'bmi': 'median'}. Default: no rules.
            For category columns: 'sequence' or 'unique'
            For numeric columns:  'mean', 'median', 'min', or 'max'
        A column with no rule here is a 'sequence', even if it is numeric:
        a BMI of 20 and one of 30 become the text '20 | 30'.

    keep_original_rows : bool
        Add the column original_rows to the clean data. It lists the rows
        of the raw data that went into each one, e.g. '0 | 1 | 2'. The
        first row of the raw data is 0. Default False.

    Example YAML
    ------------
    In the YAML of the cleaner config:

    merge_config:
      meaningful_gap_days: 1
      descriptor_cols:
        icd10_condition:  unique
        bmi_at_admission: median
      keep_original_rows: true

    Examples
    --------
    >>> IntervalsMergeConfig(
    ...     meaningful_gap_days=1,
    ...     descriptor_cols={"bmi_at_admission": "median"},
    ... )
    IntervalsMergeConfig(
      descriptor_cols     : {'bmi_at_admission': 'median'}
      keep_original_rows  : False
      meaningful_gap_days : 1
    )
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from MergeConfig
    descriptor_cols:     dict[str, str] = field(default_factory=dict)
    keep_original_rows:  bool           = False

    # Populated at this level
    meaningful_gap_days: int

    def __post_init__(self) -> None:
        # Parent constructor: the rules, and keep_original_rows
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the gap is a whole number. For Python, True is one too: 1
        gap = self.meaningful_gap_days
        if isinstance(gap, bool) or not isinstance(gap, int):
            raise TypeError(
                f"{_ERROR_PREFIX}: 'meaningful_gap_days' must be a whole "
                f"number, got {type(gap).__name__} {gap!r}"
            )
        if gap < 0:
            raise ValueError(
                f"{_ERROR_PREFIX}: 'meaningful_gap_days' must not be "
                f"negative, got {gap}"
            )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
