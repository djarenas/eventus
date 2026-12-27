"""
events_cleaner_config.py
Configuration dataclass for EventsCleaner.
Controls what counts as a valid row for a given events dataset.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
from eventus.cleaners.configs.event_consolidate_config import (
    EventConsolidateConfig,
)

_ERROR_PREFIX = "[EventsCleanerConfig] Error"


@dataclass(kw_only=True)
class EventsCleanerConfig(CleanerConfig):
    """
    I am a reproducible set of rules for what counts as a valid
    event row. I can be built from a YAML file and saved back
    to one. Every argument must be named.

    Parameters
    ----------
    normalize_dates : bool
        Strip time components — keep dates only. Default True.

    parse_dates : bool
        Auto-parse date column from strings. Default True.

    drop_duplicate_rows : bool
        Remove rows identical across entity_id, date, and
        also_defined_by columns. Default True.

    consolidate : EventConsolidateConfig | None
        Consolidate same-date records sharing the same entity and
        also_defined_by values into one event, aggregating
        descriptor columns according to declared rules.
        None (default) — no consolidation beyond deduplication.

    date_floor : str
        Reject rows with date before this value. Default "1920-01-01".

    date_ceiling : str
        Reject rows with date after this value. Default "2100-01-01".

    Example YAML
    ------------
    normalize_dates:     true
    parse_dates:         true
    drop_duplicate_rows: true
    date_floor:          "1920-01-01"
    date_ceiling:        "2030-01-01"

    consolidate:
      descriptor_cols:
        triage_level:   unique
        wait_time_mins: median
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleanerConfig
    normalize_dates:     bool = True
    parse_dates:         bool = True
    drop_duplicate_rows: bool = True
    date_floor:          str  = "1920-01-01"
    date_ceiling:        str  = "2100-01-01"

    # Populated at this level
    consolidate:         EventConsolidateConfig | None = None

    # The field that is a config itself
    NESTED_CONFIGS = {"consolidate": EventConsolidateConfig}

    def __post_init__(self) -> None:
        # Parent constructor: rules that are on or off, date limits, and
        # the type of the nested config
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
