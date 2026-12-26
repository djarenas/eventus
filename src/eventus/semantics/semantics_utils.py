"""
semantics_utils.py
Checks for the semantics classes. Each one raises an error that starts
with the error_prefix of the class that called it.
"""
from __future__ import annotations

import re

from eventus.semantics.descriptor_col_config import DescriptorColConfig

VALID_TIME_RESOLUTIONS = ("day", "hour", "minute", "second")

# Shown at the end of an error, to help the user write that part of the YAML
_ALSO_DEFINED_BY_EXAMPLE = (
    "Example:\n"
    "    also_defined_by:\n"
    "      - hospital_id\n"
    "      - plan_type"
)

DESCRIPTOR_COLS_EXAMPLE = (
    "Example:\n"
    "    descriptor_cols:\n"
    "      condition_code:\n"
    "        type: category\n"
    "      bmi_value:\n"
    "        type: numeric"
)


def validate_column_name(val, name: str, error_prefix: str) -> None:
    """Raise if val, the value of the field called name, is not text."""
    if not isinstance(val, str) or not val.strip():
        raise ValueError(
            f"{error_prefix}: '{name}' must be a non-empty string, "
            f"got {val!r}"
        )


def validate_optional_column_name(val, name: str, error_prefix: str) -> None:
    """Raise if val is given but is not text."""
    if val is None:
        return
    if not isinstance(val, str) or not val.strip():
        raise TypeError(
            f"{error_prefix}: '{name}' must be a non-empty string or "
            f"None, got {type(val).__name__} {val!r}"
        )


def validate_identity(identity, error_prefix: str) -> None:
    """Raise if identity is not None or a valid label."""
    if identity is None:
        return
    if not isinstance(identity, str) or not identity.strip():
        raise TypeError(
            f"{error_prefix}: 'identity' must be a non-empty string or "
            f"None, got {type(identity).__name__}"
        )
    if not re.match(r'^[a-zA-Z0-9_]+$', identity):
        raise ValueError(
            f"{error_prefix}: identity {identity!r} contains "
            f"invalid characters. Use only letters, numbers, and "
            f"underscores — e.g. 'inpatient_hospitalization'"
        )


def validate_also_defined_by(also_defined_by, error_prefix: str) -> None:
    """Raise if also_defined_by is not None or a list of column names."""
    if also_defined_by is None:
        return
    if not isinstance(also_defined_by, list):
        raise TypeError(
            f"{error_prefix}: 'also_defined_by' must be a list of "
            f"column name strings, "
            f"got {type(also_defined_by).__name__}.\n"
            f"{_ALSO_DEFINED_BY_EXAMPLE}"
        )
    seen = set()
    for i, item in enumerate(also_defined_by):
        if not isinstance(item, str) or not item.strip():
            raise ValueError(
                f"{error_prefix}: all items in 'also_defined_by' must be "
                f"non-empty strings. Item at index {i} is {item!r}.\n"
                f"{_ALSO_DEFINED_BY_EXAMPLE}"
            )
        if item in seen:
            raise ValueError(
                f"{error_prefix}: 'also_defined_by' contains duplicate "
                f"entry {item!r}. "
                f"Each column name must appear only once.\n"
                f"{_ALSO_DEFINED_BY_EXAMPLE}"
            )
        seen.add(item)


def validate_descriptor_cols(descriptor_cols, error_prefix: str) -> None:
    """Raise if descriptor_cols is not None or names with their configs."""
    if descriptor_cols is None:
        return
    if not isinstance(descriptor_cols, dict):
        raise TypeError(
            f"{error_prefix}: 'descriptor_cols' must be a dict mapping "
            f"column names to DescriptorColConfig objects, "
            f"got {type(descriptor_cols).__name__}.\n"
            f"{DESCRIPTOR_COLS_EXAMPLE}"
        )
    for col, cfg in descriptor_cols.items():
        # Validate key
        if not isinstance(col, str) or not col.strip():
            raise ValueError(
                f"{error_prefix}: all keys in 'descriptor_cols' must be "
                f"non-empty strings. Got key {col!r}.\n"
                f"{DESCRIPTOR_COLS_EXAMPLE}"
            )
        # Validate value — with helpful hints for common mistakes
        if isinstance(cfg, str):
            raise TypeError(
                f"{error_prefix}: descriptor_cols[{col!r}] is a string. "
                f"Each value must be a DescriptorColConfig, "
                f"not a string.\n"
                f"Use: DescriptorColConfig(type={cfg!r})\n"
                f"{DESCRIPTOR_COLS_EXAMPLE}"
            )
        if isinstance(cfg, dict):
            raise TypeError(
                f"{error_prefix}: descriptor_cols[{col!r}] is a dict. "
                f"Each value must be a DescriptorColConfig, "
                f"not a raw dict.\n"
                f"Use: DescriptorColConfig.from_dict({cfg!r})\n"
                f"Or in YAML:\n"
                f"{DESCRIPTOR_COLS_EXAMPLE}"
            )
        if not isinstance(cfg, DescriptorColConfig):
            raise TypeError(
                f"{error_prefix}: descriptor_cols[{col!r}] must be a "
                f"DescriptorColConfig, got {type(cfg).__name__}.\n"
                f"{DESCRIPTOR_COLS_EXAMPLE}"
            )


def validate_time_resolution(time_resolution, error_prefix: str) -> None:
    """Raise if time_resolution is not one of the valid ones."""
    if time_resolution not in VALID_TIME_RESOLUTIONS:
        raise ValueError(
            f"{error_prefix}: 'time_resolution' must be one of "
            f"{list(VALID_TIME_RESOLUTIONS)}, got {time_resolution!r}"
        )


def validate_disjoint(
    also_defined_by, descriptor_cols, error_prefix: str
) -> None:
    """Raise if a column is both defining and a descriptor."""
    if also_defined_by and descriptor_cols:
        overlap = set(also_defined_by) & set(descriptor_cols)
        if overlap:
            raise ValueError(
                f"{error_prefix}: columns cannot appear in both "
                f"'also_defined_by' and 'descriptor_cols': "
                f"{sorted(overlap)}"
            )
