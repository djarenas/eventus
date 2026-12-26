"""
episode_semantics.py
EpisodeSemantics — maps generic concepts to specific column names
in episode (interval) data.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.semantics.descriptor_col_config import DescriptorColConfig
from eventus.semantics.semantics_base import Semantics
import eventus.semantics.semantics_utils as utils

_ERROR_PREFIX = "[EpisodeSemantics] Error"


@dataclass(kw_only=True)
class EpisodeSemantics(Semantics):
    """
    I am a description of what columns mean in episode data.
    I hold no data and do no computation.
    Every argument must be named.

    Parameters
    ----------
    identity : str | None
        What kind of episodes these are. Letters, numbers, and underscores
        only. Flows into intermediate column names and plot titles.
        e.g. 'inpatient_hospitalization', 'medicaid_coverage'.

    entity_id_col : str
        Column identifying the entity (patient, member, etc.).

    entity_name : str | None
        What the entities are, in the plural, e.g. 'patients'. Used when
        they are counted. By default, the name of entity_id_col.

    start_time_col : str
        Column for episode start date.

    end_time_col : str
        Column for episode end date.

    also_defined_by : list[str] | None
        Columns that are part of the episode's identity — two intervals
        can only be merged if all also_defined_by columns match.
        e.g. ["hospital_id"] means a hospitalization IS defined by
        its hospital.

    descriptor_cols : dict[str, DescriptorColConfig] | None
        Columns that describe the episode but are not part of its
        identity. Each value must be a DescriptorColConfig.
        e.g. {"icd10_condition": DescriptorColConfig(type="category")}

    episode_id_col : str | None
        Optional column for a unique episode identifier.

    episode_type_col : str | None
        Optional column for episode type or category.

    time_resolution : str
        The smallest unit of time that counts: 'day' (default), 'hour',
        'minute', or 'second'. Only 'day' is used so far; the others
        give a warning.

    Example YAML
    ------------
    identity:        inpatient_hospitalization
    entity_id_col:   patient_id
    start_time_col:  admit_date
    end_time_col:    discharge_date
    also_defined_by:
      - hospital_id
    descriptor_cols:
      condition_code:
        type: category
      bmi_value:
        type: numeric

    Examples
    --------
    >>> sem = EpisodeSemantics(
    ...     identity        = "inpatient_hospitalization",
    ...     entity_id_col   = "patient_id",
    ...     start_time_col  = "admit_date",
    ...     end_time_col    = "discharge_date",
    ...     also_defined_by = ["hospital_id"],
    ...     descriptor_cols = {
    ...         "icd10_condition": DescriptorColConfig(type="category"),
    ...         "bmi_at_admission": DescriptorColConfig(type="numeric"),
    ...     },
    ... )
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Semantics
    identity:         str | None                            = None
    entity_id_col:    str                                   = ""
    entity_name:      str | None                            = None
    also_defined_by:  list[str] | None                      = None
    descriptor_cols:  dict[str, DescriptorColConfig] | None = None
    time_resolution:  str                                   = "day"

    # Populated at this level
    start_time_col:   str                                   = ""
    end_time_col:     str                                   = ""
    episode_id_col:   str | None                            = None
    episode_type_col: str | None                            = None

    # Fields a YAML file must have
    REQUIRED_FIELDS = {"entity_id_col", "start_time_col", "end_time_col"}

    def __post_init__(self) -> None:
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
        # if given, the episode ID and type columns have a name
        utils.validate_optional_column_name(
            self.episode_id_col, "episode_id_col", _ERROR_PREFIX
        )
        utils.validate_optional_column_name(
            self.episode_type_col, "episode_type_col", _ERROR_PREFIX
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr(
            "identity", "entity_id_col", "start_time_col", "end_time_col",
            "also_defined_by", "descriptor_cols",
        )
