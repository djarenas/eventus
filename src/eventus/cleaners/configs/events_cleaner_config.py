"""
events_cleaner_config.py
Configuration dataclass for EventsCleaner.
Controls what counts as a valid row for a given events dataset.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
from eventus.cleaners.configs.event_consolidate_config import (
    EventConsolidateConfig
)

_ERROR_PREFIX = "[EventsCleanerConfig] Error"


@dataclass(kw_only=True)
class EventsCleanerConfig(CleanerConfig):
    """
    I am a reproducible set of rules for what counts as a valid
    event row. I can be built from a YAML file and saved back
    to one. Every argument must be named.

    The parent constructor checks for:
      1) an input_date_format with a year, a month, and a day, if given,
      2) missing_names that are a list of text or numbers, if given,
      3) drop_columns_not_in_semantics and drop_duplicate_rows that are
         True or False,
      4) date limits that are dates, with the floor before the ceiling,
      5) a consolidate_config of the right class, if given.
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

    drop_columns_not_in_semantics : bool
        Drop the columns that the semantics does not mention. Default
        True. If False they are kept, but then the rows cannot be merged:
        there are no rules for those columns.

    drop_duplicate_rows : bool
        Remove rows identical across entity_id, date, and
        also_defined_by columns. Default True.

    consolidate_config : EventConsolidateConfig | None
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
    input_date_format:   "%m/%d/%Y"
    missing_names:       ["N/A", -99]
    drop_columns_not_in_semantics: true
    drop_duplicate_rows: true
    date_floor:          "1920-01-01"
    date_ceiling:        "2030-01-01"

    consolidate_config:
      descriptor_cols:
        triage_level:   unique
        wait_time_mins: median
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleanerConfig
    input_date_format:   str | None                    = None
    missing_names:       list | None                   = None
    drop_columns_not_in_semantics: bool = True
    drop_duplicate_rows: bool                          = True
    date_floor:          str                           = "1920-01-01"
    date_ceiling:        str                           = "2100-01-01"

    # Populated at this level
    consolidate_config:  EventConsolidateConfig | None = None

    # The field that is a config itself
    NESTED_CONFIGS = {"consolidate_config": EventConsolidateConfig}

    def __post_init__(self) -> None:
        # Parent constructor: date format, missing names, date limits,
        # duplicates, and the type of consolidate_config
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
