"""
analysis_period_semantics.py
AnalysisPeriodSemantics — maps generic concepts to specific column names
in analysis period data.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.semantics.descriptor_col_config import DescriptorColConfig
from eventus.semantics.semantics_base import Semantics
import eventus.semantics.semantics_utils as utils

_ERROR_PREFIX = "[AnalysisPeriodSemantics] Error"


@dataclass(kw_only=True)
class AnalysisPeriodSemantics(Semantics):
    """
    I am a description of what columns mean in analysis period data.
    I hold no data and do no computation.

    An analysis period is the period in which an entity is analyzed. There
    is one per entity, and each can have its own dates. Every argument
    must be named.

    Parameters
    ----------
    identity : str | None
        What kind of analysis periods these are. Letters, numbers, and
        underscores only. e.g. 'medicaid_2022', 'age_18_to_21'.

    entity_id_col : str
        Column identifying the entity (patient, member, etc.).

    entity_name : str | None
        What the entities are, in the plural, e.g. 'patients'. Used when
        they are counted. By default, the name of entity_id_col.

    also_defined_by : None
        Must be left out. The entity is all that defines an analysis
        period, so filling this in is an error.

    descriptor_cols : None
        Must be left out. Descriptors are not supported for analysis
        periods, so filling this in is an error.

    start_time_col : str
        Column for the first day of the period.

    end_time_col : str
        Column for the last day of the period.

    time_resolution : str
        The smallest unit of time that counts: 'day' (default), 'hour',
        'minute', or 'second'. Only 'day' is used so far; the others
        give a warning.

    Examples
    --------
    >>> AnalysisPeriodSemantics(
    ...     identity       = "medicaid_2022",
    ...     entity_id_col  = "patient_id",
    ...     start_time_col = "analysis_start",
    ...     end_time_col   = "analysis_end",
    ... )
    AnalysisPeriodSemantics(
      identity        : 'medicaid_2022'
      entity_id_col   : 'patient_id'
      start_time_col  : 'analysis_start'
      end_time_col    : 'analysis_end'
    )
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Semantics
    # also_defined_by and descriptor_cols must stay None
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
        # defining and descriptor columns are left out
        self._validate_no_defining_cols()
        self._validate_no_descriptor_cols()
        # Parent constructor: identity and entity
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

    # ── Validators ────────────────────────────────────────────────────────

    def _validate_no_defining_cols(self) -> None:
        """Raise if also_defined_by is filled in."""
        if self.also_defined_by is not None:
            raise ValueError(
                f"{_ERROR_PREFIX}: 'also_defined_by' must be left "
                f"out. An analysis period is defined only by its entity, "
                f"one period per entity."
            )

    def _validate_no_descriptor_cols(self) -> None:
        """Raise if descriptor_cols is filled in."""
        if self.descriptor_cols is not None:
            raise ValueError(
                f"{_ERROR_PREFIX}: 'descriptor_cols' must be left "
                f"out. Descriptors are not supported for analysis periods."
            )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr(
            "identity", "entity_id_col", "start_time_col", "end_time_col"
        )
