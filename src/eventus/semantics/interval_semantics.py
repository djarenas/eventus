"""
interval_semantics.py
IntervalSemantics — the parent of EpisodeSemantics and
AnalysisPeriodSemantics.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.semantics.descriptor_col_config import DescriptorColConfig
from eventus.semantics.semantics_base import Semantics
import eventus.semantics.semantics_utils as utils

_ERROR_PREFIX = "[IntervalSemantics] Error"


@dataclass(kw_only=True)
class IntervalSemantics(Semantics):
    """
    I am what the semantics of everything with a start and an end have in
    common: the columns for the two dates.
    I hold no data and do no computation.

    I am never created directly. A child adds its own columns as
    dataclass fields, checks them, and has its own __repr__.

    In construction, every argument must be named.

    Parameters
    ----------
    identity : str | None
        What kind of data this is. Letters, numbers, and underscores
        only. Flows into intermediate column names and plot titles.

    entity_id_col : str
        Column identifying the entity (patient, member, etc.).

    entity_name : str | None
        What the entities are, in the plural, e.g. 'patients'. Used when
        they are counted. By default, the name of entity_id_col.

    also_defined_by : list[str] | None
        Columns that, with the entity and dates, define a row.

    descriptor_cols : dict[str, DescriptorColConfig] | None
        Columns that describe a row but do not define it.

    time_resolution : str
        The smallest unit of time that counts: 'day' (default), 'hour',
        'minute', or 'second'. Only 'day' is used so far; the others
        give a warning.

    start_time_col : str
        Column for the start date.

    end_time_col : str
        Column for the end date.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Semantics
    identity:        str | None                            = None
    entity_id_col:   str                                   = ""
    entity_name:     str | None                            = None
    also_defined_by: list[str] | None                      = None
    descriptor_cols: dict[str, DescriptorColConfig] | None = None
    time_resolution: str                                   = "day"

    # Populated at this level
    start_time_col:  str                                   = ""
    end_time_col:    str                                   = ""

    # Fields a YAML file must have
    REQUIRED_FIELDS = {"entity_id_col", "start_time_col", "end_time_col"}

    def __post_init__(self) -> None:
        if type(self) is IntervalSemantics:
            raise TypeError(
                f"{_ERROR_PREFIX}: IntervalSemantics is a parent class. "
                f"Use EpisodeSemantics or AnalysisPeriodSemantics."
            )
        # Parent constructor: identity, entity, defining, and
        # descriptor columns
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e
        # the start and end columns have a name
        utils.validate_column_name(
            self.start_time_col, "start_time_col", _ERROR_PREFIX
        )
        utils.validate_column_name(
            self.end_time_col, "end_time_col", _ERROR_PREFIX
        )
