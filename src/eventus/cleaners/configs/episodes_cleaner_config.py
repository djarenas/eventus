"""
episodes_cleaner_config.py
Configuration dataclass for EpisodesCleaner.
Controls what counts as a valid row for a given dataset.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
from eventus.cleaners.configs.merge_config import MergeConfig

_ERROR_PREFIX = "[EpisodesCleanerConfig] Error"
_VALID_CAUSALITY = {"reject", "swap"}


@dataclass(kw_only=True)
class EpisodesCleanerConfig(CleanerConfig):
    """
    I am a reproducible set of rules for what counts as a valid episode
    row. I can be built from a YAML file and saved back to one.
    Every argument must be named.

    Parameters
    ----------
    normalize_dates : bool
        Strip time components from date columns — keep dates only.
        Default True.

    coalesce_dates : bool
        If a row is missing start OR end (but not both), fill the missing
        value from the other. If False (default), rows missing either
        date are rejected. Either way recorded in the quality report.

    causality_check : str
        What to do when end date is before start date.
        "reject" (default) — reject the row.
        "swap"             — swap start and end dates and keep the row.

    parse_dates : bool
        Auto-parse date columns from strings. Default True.

    drop_duplicate_rows : bool
        Remove rows identical across entity_id, start, and end.
        Default True.

    merge : MergeConfig | None
        Merge overlapping or adjacent intervals after all other cleaning.
        None (default) — no merging.
        MergeConfig    — merge with the declared rules.

    date_floor : str
        Reject rows with start date before this date. Default "1920-01-01".

    date_ceiling : str
        Reject rows with end date after this date. Default "2100-01-01".

    Example YAML
    ------------
    normalize_dates:     true
    coalesce_dates:      false
    causality_check:     reject
    parse_dates:         true
    drop_duplicate_rows: true
    date_floor:          "1920-01-01"
    date_ceiling:        "2100-01-01"

    merge:
      meaningful_gap_days: 1
      descriptor_cols:
        icd10_condition:  unique
        bmi_at_admission: median
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleanerConfig
    normalize_dates:     bool = True
    parse_dates:         bool = True
    drop_duplicate_rows: bool = True
    date_floor:          str  = "1920-01-01"
    date_ceiling:        str  = "2100-01-01"

    # Populated at this level
    coalesce_dates:      bool               = False
    causality_check:     str                = "reject"
    merge:               MergeConfig | None = None

    # The field that is a config itself
    NESTED_CONFIGS = {"merge": MergeConfig}

    def __post_init__(self) -> None:
        # Parent constructor: rules that are on or off, date limits, and
        # the type of the nested config
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e
        # filling in a missing date is on or off
        if not isinstance(self.coalesce_dates, bool):
            raise TypeError(
                f"{_ERROR_PREFIX}: 'coalesce_dates' must be True or False, "
                f"got {type(self.coalesce_dates).__name__} "
                f"{self.coalesce_dates!r}"
            )
        # the causality check is one of the valid ones
        if self.causality_check not in _VALID_CAUSALITY:
            raise ValueError(
                f"{_ERROR_PREFIX}: causality_check must be one of "
                f"{sorted(_VALID_CAUSALITY)}, got {self.causality_check!r}"
            )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
