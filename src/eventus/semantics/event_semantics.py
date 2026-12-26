"""
event_semantics.py
EventSemantics — maps generic concepts to specific column names
in event (point-in-time) data.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.semantics.descriptor_col_config import DescriptorColConfig
from eventus.semantics.semantics_base import Semantics
import eventus.semantics.semantics_utils as utils

_ERROR_PREFIX = "[EventSemantics] Error"


@dataclass(kw_only=True)
class EventSemantics(Semantics):
    """
    I am a description of what columns mean in event data.
    I hold no data and do no computation.
    Every argument must be named.

    Parameters
    ----------
    identity : str | None
        What kind of events these are. Letters, numbers, and
        underscores only. Flows into intermediate column names and
        plot titles. e.g. 'ed_visit', 'hepatitis_b_vaccination'.

    entity_id_col : str
        Column identifying the entity (patient, member, etc.).

    entity_name : str | None
        What the entities are, in the plural, e.g. 'patients'. Used when
        they are counted. By default, the name of entity_id_col.

    date_col : str
        Column for the event date.

    also_defined_by : list[str] | None
        Columns that are part of the event's identity — two events
        on the same date can only be deduplicated if all
        also_defined_by columns match.
        e.g. ["hospital_id"] means an ED visit IS defined by its
        hospital.

    descriptor_cols : dict[str, DescriptorColConfig] | None
        Columns that describe the event but are not part of its
        identity. Each value must be a DescriptorColConfig.
        e.g. {"triage_level": DescriptorColConfig(type="category")}

    event_id_col : str | None
        Optional column for a unique event identifier.

    time_resolution : str
        The smallest unit of time that counts: 'day' (default), 'hour',
        'minute', or 'second'. Only 'day' is used so far; the others
        give a warning.

    Example YAML
    ------------
    identity:        ed_visit
    entity_id_col:   patient_id
    date_col:        ed_visit_date
    also_defined_by:
      - hospital_id
    descriptor_cols:
      triage_level:
        type: category
      wait_time_mins:
        type: numeric

    Examples
    --------
    >>> sem = EventSemantics(
    ...     identity          = "ed_visit",
    ...     entity_id_col     = "patient_id",
    ...     date_col          = "ed_visit_date",
    ...     also_defined_by   = ["hospital_id"],
    ...     descriptor_cols   = {
    ...         "triage_level":   DescriptorColConfig(type="category"),
    ...         "wait_time_mins": DescriptorColConfig(type="numeric"),
    ...     },
    ... )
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
    date_col:        str                                   = ""
    event_id_col:    str | None                            = None

    # Fields a YAML file must have
    REQUIRED_FIELDS = {"entity_id_col", "date_col"}

    def __post_init__(self) -> None:
        # Parent constructor: identity, entity, defining, and
        # descriptor columns
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e
        # the date column has a name
        utils.validate_column_name(self.date_col, "date_col", _ERROR_PREFIX)
        # if given, the event ID column has a name
        utils.validate_optional_column_name(
            self.event_id_col, "event_id_col", _ERROR_PREFIX
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr(
            "identity", "entity_id_col", "date_col",
            "also_defined_by", "descriptor_cols",
        )
