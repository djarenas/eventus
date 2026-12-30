"""
semantics_base.py
Semantics — the parent of EpisodeSemantics, EventSemantics, and
AnalysisPeriodSemantics.
"""
from __future__ import annotations

import warnings
import yaml
from abc import ABC
from dataclasses import dataclass, fields
from typing import Any

from eventus.semantics.descriptor_col_config import DescriptorColConfig
import eventus.semantics.semantics_utils as utils

_ERROR_PREFIX = "[Semantics] Error"


@dataclass(kw_only=True)
class Semantics(ABC):
    """
    I am what every semantics has in common: 1) the necessary fields,
    2) the validation of those fields, 3) reading YAMLs, and 4) saving
    into YAMLs.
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
    """

    # ── Attributes ───────────────────────────────────────────────────────
    identity:        str | None                            = None
    entity_id_col:   str                                   = ""
    entity_name:     str | None                            = None
    also_defined_by: list[str] | None                      = None
    descriptor_cols: dict[str, DescriptorColConfig] | None = None
    time_resolution: str                                   = "day"

    # Fields a YAML file must have. A child adds its own.
    REQUIRED_FIELDS = {"entity_id_col"}

    def __post_init__(self) -> None:
        if type(self) is Semantics:
            raise TypeError(
                f"{_ERROR_PREFIX}: Semantics is a parent class. "
                f"Use EpisodeSemantics, EventSemantics, or "
                f"AnalysisPeriodSemantics."
            )
        # the entity column has a name
        utils.validate_column_name(
            self.entity_id_col, "entity_id_col", _ERROR_PREFIX
        )
        # if given, the entities have a name. If not, use their column
        utils.validate_optional_column_name(
            self.entity_name, "entity_name", _ERROR_PREFIX
        )
        if self.entity_name is None:
            self.entity_name = self.entity_id_col
        # if given, identity has only letters, numbers, and underscores
        utils.validate_identity(self.identity, _ERROR_PREFIX)
        # if given, a list of column names, none repeated
        utils.validate_also_defined_by(self.also_defined_by, _ERROR_PREFIX)
        # if given, each column name has a DescriptorColConfig
        utils.validate_descriptor_cols(self.descriptor_cols, _ERROR_PREFIX)
        # no column is both defining and a descriptor
        utils.validate_disjoint(
            self.also_defined_by, self.descriptor_cols, _ERROR_PREFIX
        )
        # the time resolution is one of the valid ones
        utils.validate_time_resolution(self.time_resolution, _ERROR_PREFIX)
        if self.time_resolution != "day":
            warnings.warn(
                f"[Semantics] Warning: time_resolution "
                f"{self.time_resolution!r} is not used yet. eventus still "
                f"works in whole days.",
                UserWarning,
                # point at the user's line: one more for each class between
                stacklevel=3 + type(self).__mro__.index(Semantics),
            )

    # ── Convenience properties ────────────────────────────────────────────

    @property
    def metadata_cols(self) -> list[str]:
        """All metadata column names — also_defined_by + descriptor_cols."""
        cols = list(self.also_defined_by or [])
        cols += list(
            self.descriptor_cols.keys() if self.descriptor_cols else []
        )
        return cols

    # ── Alternate Constructors ────────────────────────────────────────────

    @classmethod
    def build_from_dict(cls, data_dict: dict) -> "Semantics":
        """
        Build this semantics from a dictionary.

        Parameters
        ----------
        data_dict : dict
            Its keys are the child's parameters.
        """
        # name the class being built, not the parent
        error_prefix = f"[{cls.__name__}] Error"

        if not isinstance(data_dict, dict):
            raise ValueError(
                f"{error_prefix}: must be a mapping, "
                f"got {type(data_dict).__name__}"
            )

        missing = cls.REQUIRED_FIELDS - set(data_dict.keys())
        if missing:
            raise ValueError(
                f"{error_prefix}: missing required fields: "
                f"{sorted(missing)}"
            )

        unknown = set(data_dict.keys()) - {f.name for f in fields(cls)}
        if unknown:
            raise ValueError(
                f"{error_prefix}: unrecognized fields: "
                f"{sorted(unknown)}"
            )

        # were these columns forgotten, or are there none? Do not guess
        for name in ("also_defined_by", "descriptor_cols"):
            if name in data_dict and data_dict[name] is None:
                raise ValueError(
                    f"{error_prefix}: {name!r} is empty. Write its columns. "
                    f"If there are none, leave it out."
                )

        # a copy, so the dictionary passed in is not changed
        cfg = dict(data_dict)

        # Parse descriptor_cols from raw dicts
        if "descriptor_cols" in cfg:
            raw = cfg["descriptor_cols"]
            if not isinstance(raw, dict):
                raise TypeError(
                    f"{error_prefix}: 'descriptor_cols' must be "
                    f"a mapping, got {type(raw).__name__}.\n"
                    f"{utils.DESCRIPTOR_COLS_EXAMPLE}"
                )
            cfg["descriptor_cols"] = {
                col: DescriptorColConfig.from_dict(dcfg)
                for col, dcfg in raw.items()
            }

        return cls(**cfg)

    @classmethod
    def build_from_yaml(cls, path) -> "Semantics":
        """
        Build this semantics from a YAML file.

        Parameters
        ----------
        path : str | pathlib.Path
            Path to the YAML file. Its keys are the child's parameters.
        """
        with open(path, "r") as f:
            data_dict = yaml.safe_load(f)

        try:
            return cls.build_from_dict(data_dict)
        except (TypeError, ValueError) as e:
            # name the file too, and keep the original error
            raise type(e)(f"In '{path}': {e}") from e

    # ── Saving ────────────────────────────────────────────────────────────

    def save_to_yaml(self, path) -> None:
        """
        Save this semantics to a YAML file.

        Parameters
        ----------
        path : str | pathlib.Path
            Where to write the file. Optional fields that are not set are
            left out.
        """
        names  = [f.name for f in fields(self)]
        always = [n for n in names if n in {"identity", *self.REQUIRED_FIELDS}]
        others = [n for n in names if n not in always]
        out: dict[str, Any] = {}
        for name in always + others:
            val = getattr(self, name)
            if name not in always and not val:
                continue
            if name == "descriptor_cols":
                val = {
                    col: {"type": cfg.type, "timeline": cfg.timeline}
                    for col, cfg in val.items()
                }
            out[name] = val

        with open(path, "w") as f:
            yaml.dump(out, f, sort_keys=False, default_flow_style=False)

    # ── Printing ──────────────────────────────────────────────────────────

    def _format_repr(self, *names: str) -> str:
        """
        Lay out the named fields for a child's __repr__, one per line.

        Descriptor columns are shown by name only, without their configs.
        """
        lines = []
        for name in names:
            val = getattr(self, name)
            if name in ("also_defined_by", "descriptor_cols"):
                val = list(val or [])
            lines.append(f"  {name:<16}: {val!r}\n")
        return f"{type(self).__name__}(\n{''.join(lines)})"
