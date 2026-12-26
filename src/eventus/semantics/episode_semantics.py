"""
episode_semantics.py
EpisodeSemantics — maps generic concepts to specific column names
in episode (interval) data.
"""
from __future__ import annotations

from dataclasses import dataclass

from eventus.semantics.descriptor_col_config import DescriptorColConfig
from eventus.semantics.semantics_base import Semantics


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

    _REQUIRED_COLS    = ("entity_id_col", "start_time_col", "end_time_col")
    _OPTIONAL_COLS    = ("episode_id_col", "episode_type_col")
    _IDENTITY_EXAMPLE = "inpatient_hospitalization"
    _ALSO_DEFINED_BY_EXAMPLE = (
        "Example:\n"
        "    also_defined_by:\n"
        "      - hospital_id\n"
        "      - plan_type"
    )
    _DESCRIPTOR_COLS_EXAMPLE = (
        "Example:\n"
        "    descriptor_cols:\n"
        "      condition_code:\n"
        "        type: category\n"
        "      bmi_value:\n"
        "        type: numeric"
    )

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Semantics
    identity:         str | None                            = None
    entity_id_col:    str                                   = ""
    also_defined_by:  list[str] | None                      = None
    descriptor_cols:  dict[str, DescriptorColConfig] | None = None

    # Populated at this level
    start_time_col:   str                                   = ""
    end_time_col:     str                                   = ""
    episode_id_col:   str | None                            = None
    episode_type_col: str | None                            = None

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr(
            "identity", "entity_id_col", "start_time_col", "end_time_col",
            "also_defined_by", "descriptor_cols",
        )
