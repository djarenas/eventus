"""
semantics_base.py
Semantics — the parent of EpisodeSemantics, EventSemantics, and
ObsPeriodSemantics.
"""
from __future__ import annotations

import re
import yaml
from abc import ABC
from dataclasses import dataclass, fields
from typing import Any, ClassVar, TypeVar

from eventus.semantics.descriptor_col_config import DescriptorColConfig

_S = TypeVar("_S", bound="Semantics")


@dataclass(kw_only=True)
class Semantics(ABC):
    """
    I am what every semantics has in common: 1) the necessary fields,
    2) the validation of those fields, 3) reading YAMLs, and 4) saving
    into YAMLs.
    I hold no data and do no computation.

    I am never created directly. A child adds its own columns as
    dataclass fields and names them in the class variables below.
    It also has its own __repr__, and any rules that only it needs.

    In construction, every argument must be named.

    Parameters
    ----------
    identity : str | None
        What kind of data this is. Letters, numbers, and underscores
        only. Flows into intermediate column names and plot titles.

    entity_id_col : str
        Column identifying the entity (patient, member, etc.).

    also_defined_by : list[str] | None
        Columns that, with the entity and dates, define a row.

    descriptor_cols : dict[str, DescriptorColConfig] | None
        Columns that describe a row but do not define it.
    """

    # ── Set by each child ────────────────────────────────────────────────
    _REQUIRED_COLS:           ClassVar[tuple[str, ...]] = ("entity_id_col",)
    _OPTIONAL_COLS:           ClassVar[tuple[str, ...]] = ()
    _IDENTITY_EXAMPLE:        ClassVar[str]             = ""
    _ALSO_DEFINED_BY_EXAMPLE: ClassVar[str]             = ""
    _DESCRIPTOR_COLS_EXAMPLE: ClassVar[str]             = ""

    # ── Attributes ───────────────────────────────────────────────────────
    identity:        str | None                            = None
    entity_id_col:   str                                   = ""
    also_defined_by: list[str] | None                      = None
    descriptor_cols: dict[str, DescriptorColConfig] | None = None

    def __post_init__(self) -> None:
        if type(self) is Semantics:
            raise TypeError(
                f"{self._error_prefix()}: Semantics is a parent class. "
                f"Use EpisodeSemantics, EventSemantics, or "
                f"ObsPeriodSemantics."
            )
        self._validate_required_cols()
        self._validate_identity()
        self._validate_also_defined_by()
        self._validate_descriptor_cols()
        self._validate_optional_cols()
        self._validate_disjoint()

    @classmethod
    def _error_prefix(cls) -> str:
        """Start of every error message, naming the child class."""
        return f"[{cls.__name__}] Error"

    # ── Validators ────────────────────────────────────────────────────────

    def _validate_required_cols(self) -> None:
        """Raise if a required column name is missing or empty."""
        for attr in self._REQUIRED_COLS:
            val = getattr(self, attr)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(
                    f"{self._error_prefix()}: '{attr}' must be a non-empty "
                    f"string, got {val!r}"
                )

    def _validate_identity(self) -> None:
        """Raise if identity is set but is not a valid label."""
        if self.identity is None:
            return
        if not isinstance(self.identity, str) or not self.identity.strip():
            raise TypeError(
                f"{self._error_prefix()}: 'identity' must be a non-empty "
                f"string or None, got {type(self.identity).__name__}"
            )
        if not re.match(r'^[a-zA-Z0-9_]+$', self.identity):
            raise ValueError(
                f"{self._error_prefix()}: identity {self.identity!r} contains "
                f"invalid characters. Use only letters, numbers, and "
                f"underscores — e.g. '{self._IDENTITY_EXAMPLE}'"
            )

    def _validate_also_defined_by(self) -> None:
        """Raise if also_defined_by is not a list of unique column names."""
        if self.also_defined_by is None:
            return
        if not isinstance(self.also_defined_by, list):
            raise TypeError(
                f"{self._error_prefix()}: 'also_defined_by' must be a list of "
                f"column name strings, "
                f"got {type(self.also_defined_by).__name__}.\n"
                f"{self._ALSO_DEFINED_BY_EXAMPLE}"
            )
        seen = set()
        for i, item in enumerate(self.also_defined_by):
            if not isinstance(item, str) or not item.strip():
                raise ValueError(
                    f"{self._error_prefix()}: all items in 'also_defined_by' "
                    f"must be non-empty strings. "
                    f"Item at index {i} is {item!r}.\n"
                    f"{self._ALSO_DEFINED_BY_EXAMPLE}"
                )
            if item in seen:
                raise ValueError(
                    f"{self._error_prefix()}: 'also_defined_by' contains "
                    f"duplicate entry {item!r}. "
                    f"Each column name must appear only once.\n"
                    f"{self._ALSO_DEFINED_BY_EXAMPLE}"
                )
            seen.add(item)

    def _validate_descriptor_cols(self) -> None:
        """Raise if descriptor_cols does not map names to their configs."""
        if self.descriptor_cols is None:
            return
        if not isinstance(self.descriptor_cols, dict):
            raise TypeError(
                f"{self._error_prefix()}: 'descriptor_cols' must be a dict "
                f"mapping column names to DescriptorColConfig objects, "
                f"got {type(self.descriptor_cols).__name__}.\n"
                f"{self._DESCRIPTOR_COLS_EXAMPLE}"
            )
        for col, cfg in self.descriptor_cols.items():
            if not isinstance(col, str) or not col.strip():
                raise ValueError(
                    f"{self._error_prefix()}: all keys in 'descriptor_cols' "
                    f"must be non-empty strings. Got key {col!r}.\n"
                    f"{self._DESCRIPTOR_COLS_EXAMPLE}"
                )
            # Hints for the two common mistakes, a string and a raw dict
            where = f"{self._error_prefix()}: descriptor_cols[{col!r}]"
            if isinstance(cfg, str):
                raise TypeError(
                    f"{where} is a string. "
                    f"Each value must be a DescriptorColConfig, "
                    f"not a string.\n"
                    f"Use: DescriptorColConfig(type={cfg!r})\n"
                    f"{self._DESCRIPTOR_COLS_EXAMPLE}"
                )
            if isinstance(cfg, dict):
                raise TypeError(
                    f"{where} is a dict. "
                    f"Each value must be a DescriptorColConfig, "
                    f"not a raw dict.\n"
                    f"Use: DescriptorColConfig.from_dict({cfg!r})\n"
                    f"Or in YAML:\n"
                    f"{self._DESCRIPTOR_COLS_EXAMPLE}"
                )
            if not isinstance(cfg, DescriptorColConfig):
                raise TypeError(
                    f"{where} must be a "
                    f"DescriptorColConfig, got {type(cfg).__name__}.\n"
                    f"{self._DESCRIPTOR_COLS_EXAMPLE}"
                )

    def _validate_optional_cols(self) -> None:
        """Raise if an optional column name is set but empty."""
        for attr in self._OPTIONAL_COLS:
            val = getattr(self, attr)
            if val is None:
                continue
            if not isinstance(val, str) or not val.strip():
                raise TypeError(
                    f"{self._error_prefix()}: '{attr}' must be a non-empty "
                    f"string or None, got {type(val).__name__} {val!r}"
                )

    def _validate_disjoint(self) -> None:
        """Raise if a column is both defining and a descriptor."""
        overlap = set(self.also_defined_by or []) & set(
            self.descriptor_cols or {}
        )
        if overlap:
            raise ValueError(
                f"{self._error_prefix()}: columns cannot appear in both "
                f"'also_defined_by' and 'descriptor_cols': {sorted(overlap)}"
            )

    # ── Convenience properties ────────────────────────────────────────────

    @property
    def metadata_cols(self) -> list[str]:
        """All metadata column names — also_defined_by + descriptor_cols."""
        return [*(self.also_defined_by or []), *(self.descriptor_cols or {})]

    # ── Construction ──────────────────────────────────────────────────────

    @classmethod
    def build_from_yaml(cls: type[_S], path) -> _S:
        """
        Build this semantics from a YAML file.

        Parameters
        ----------
        path : str | pathlib.Path
            Path to the YAML file. Its keys are the child's parameters.
        """
        with open(path, "r") as f:
            cfg = yaml.safe_load(f)

        if not isinstance(cfg, dict):
            raise ValueError(
                f"{cls._error_prefix()}: YAML at '{path}' must be a mapping, "
                f"got {type(cfg).__name__}"
            )

        missing = set(cls._REQUIRED_COLS) - set(cfg)
        if missing:
            raise ValueError(
                f"{cls._error_prefix()}: missing required fields in "
                f"'{path}': {sorted(missing)}"
            )

        unknown = set(cfg) - {f.name for f in fields(cls)}
        if unknown:
            raise ValueError(
                f"{cls._error_prefix()}: unrecognized fields in '{path}': "
                f"{sorted(unknown)}"
            )

        raw = cfg.get("descriptor_cols")
        if raw is not None:
            if not isinstance(raw, dict):
                raise TypeError(
                    f"{cls._error_prefix()}: 'descriptor_cols' in '{path}' "
                    f"must be a mapping, got {type(raw).__name__}.\n"
                    f"{cls._DESCRIPTOR_COLS_EXAMPLE}"
                )
            cfg["descriptor_cols"] = {
                col: DescriptorColConfig.from_dict(dcfg)
                for col, dcfg in raw.items()
            }

        return cls(**cfg)

    def save_to_yaml(self, path) -> None:
        """
        Save this semantics to a YAML file.

        Parameters
        ----------
        path : str | pathlib.Path
            Where to write the file. Optional fields that are not set are
            left out.
        """
        always = ["identity", *self._REQUIRED_COLS]
        others = [f.name for f in fields(self) if f.name not in always]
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
