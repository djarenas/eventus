"""
merge_config_base.py
MergeConfig — the parent of IntervalsMergeConfig and EventsMergeConfig.
"""
from __future__ import annotations

import copy
from abc import ABC
from dataclasses import MISSING, dataclass, field, fields
from typing import Any

import eventus.contracts as contracts
from eventus.semantics.semantics_base import Semantics

_ERROR_PREFIX = "[MergeConfig] Error"

# The rules for each type of descriptor column
_RULES = {
    "category": contracts.CATEGORY_MERGING_RULES,
    "numeric":  contracts.NUMERIC_MERGING_RULES,
}


@dataclass(kw_only=True)
class MergeConfig(ABC):
    """
    I am the rules for merging rows into one, for any kind of data:
    1) how to combine the values of each descriptor column,
    2) whether to keep a list of the raw rows that were merged,
    3) the validation of those rules, alone and against the semantics.

    I do not say which rows are merged. The columns that must match are in
    the also_defined_by of the semantics, since they define the data. How
    close in time the rows must be is for my children.

    I hold no data and merge nothing; I tell the cleaner class how to do it.

    I am never created directly. A child adds its own rules as dataclass
    fields, checks them, and has its own __repr__.

    In construction, every argument must be named.

    My constructor checks for:
      1) descriptor_cols that are a dictionary, with rules that exist,
      2) a keep_original_rows that is True or False.

    Parameters
    ----------
    descriptor_cols : dict[str, str]
        How to combine each descriptor column of the semantics, e.g.
        {'bmi': 'median'}. Default: no rules.
            For category columns: 'sequence' or 'unique'
            For numeric columns:  'mean', 'median', 'min', or 'max'
        Every numeric column needs a rule. A category with none is a
        'sequence'.

    keep_original_rows : bool
        Add the column original_rows to the clean data. It lists the rows
        of the raw data that went into each one, e.g. '0 | 1 | 2'. The
        first row of the raw data is 0. Default False.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    descriptor_cols:    dict[str, str] = field(default_factory=dict)
    keep_original_rows: bool           = False

    def __post_init__(self) -> None:
        # Check no one built an object from this abstract class
        if type(self) is MergeConfig:
            raise TypeError(
                f"{_ERROR_PREFIX}: MergeConfig is a parent class. Use "
                f"IntervalsMergeConfig or EventsMergeConfig."
            )
        # the rules are a dictionary
        if not isinstance(self.descriptor_cols, dict):
            raise TypeError(
                f"{_ERROR_PREFIX}: 'descriptor_cols' must be a dictionary "
                f"such as {{'bmi': 'median'}}, "
                f"got {type(self.descriptor_cols).__name__}"
            )
        # every rule exists
        valid = [rule for rules in _RULES.values() for rule in rules]
        for col, rule in self.descriptor_cols.items():
            if rule not in valid:
                raise ValueError(
                    f"{_ERROR_PREFIX}: there is no rule {rule!r}, for "
                    f"column {col!r}. Valid rules: {valid}"
                )
        # keeping the original rows is on or off
        if not isinstance(self.keep_original_rows, bool):
            raise TypeError(
                f"{_ERROR_PREFIX}: 'keep_original_rows' must be True or "
                f"False, got {type(self.keep_original_rows).__name__} "
                f"{self.keep_original_rows!r}"
            )

    # ── Alternate Constructor ─────────────────────────────────────────────

    @classmethod
    def build_from_dict(cls, data_dict: dict) -> "MergeConfig":
        """
        Build this config from a dictionary, e.g. a section of a YAML.

        Parameters
        ----------
        data_dict : dict
            Its keys are the child's parameters. Those left out keep
            their default.
        """
        # name the class being built, not the parent
        error_prefix = f"[{cls.__name__}] Error"

        if not isinstance(data_dict, dict):
            raise ValueError(
                f"{error_prefix}: must be a mapping, "
                f"got {type(data_dict).__name__}"
            )

        # a misspelled name would be ignored without a word
        valid   = {f.name for f in fields(cls)}
        unknown = set(data_dict.keys()) - valid
        if unknown:
            raise ValueError(
                f"{error_prefix}: unrecognized fields: "
                f"{sorted(unknown, key=str)}. "
                f"Valid fields: {sorted(valid)}"
            )

        # those with no default must be there
        required = {
            f.name for f in fields(cls)
            if f.default is MISSING and f.default_factory is MISSING
        }
        missing = required - set(data_dict.keys())
        if missing:
            raise ValueError(
                f"{error_prefix}: missing required fields: {sorted(missing)}"
            )

        # a copy, so nobody else can change my rules
        return cls(**copy.deepcopy(data_dict))

    # ── Saving ────────────────────────────────────────────────────────────

    def convert_to_dict(self) -> dict[str, Any]:
        """
        Convert this config to a dictionary, for the YAML of the cleaner.

        Its keys are the child's parameters, and all are there.
        """
        # a copy, so nobody else can change my rules
        return {
            f.name: copy.deepcopy(getattr(self, f.name))
            for f in fields(self)
        }

    # ── Checks against the semantics ──────────────────────────────────────

    def validate_against_semantics(self, semantics: Semantics) -> None:
        """
        Raise if my rules do not fit the columns of the semantics.

        For the cleaner to call, since I do not know the semantics. Each
        column must be one of its descriptor columns, and have a rule for
        its type. No numeric column can be left without one.

        Parameters
        ----------
        semantics : Semantics
            What the columns of the data mean.
        """
        error_prefix = f"[{type(self).__name__}] Error"
        descriptors  = semantics.descriptor_cols or {}

        # the columns that must match have nothing to combine
        defining = set(self.descriptor_cols) & set(
            semantics.also_defined_by or []
        )
        if defining:
            raise ValueError(
                f"{error_prefix}: 'descriptor_cols' must not have columns "
                f"that are in also_defined_by: {sorted(defining)}. Rows are "
                f"merged only if those are the same."
            )
        # the semantics says what each column is
        undeclared = set(self.descriptor_cols) - set(descriptors)
        if undeclared:
            raise ValueError(
                f"{error_prefix}: 'descriptor_cols' has columns that are "
                f"not in the descriptor_cols of the "
                f"{type(semantics).__name__}: {sorted(undeclared)}. Add "
                f"them there first."
            )
        # a category has no median, and a number is not joined as text
        for col, rule in self.descriptor_cols.items():
            col_type = descriptors[col].type
            if rule not in _RULES[col_type]:
                raise ValueError(
                    f"{error_prefix}: the rule {rule!r} is not for column "
                    f"{col!r}, which is {col_type}. Valid rules: "
                    f"{list(_RULES[col_type])}"
                )
        # joined as text, a BMI of 20 and one of 30 would be '20 | 30'
        no_rule = [
            col for col, config in descriptors.items()
            if config.type == "numeric" and col not in self.descriptor_cols
        ]
        if no_rule:
            raise ValueError(
                f"{error_prefix}: these numeric columns have no rule to "
                f"merge them: {no_rule}. Add them to the descriptor_cols of "
                f"merge_config, with one of {list(_RULES['numeric'])}."
            )

    # ── Printing ──────────────────────────────────────────────────────────

    def _format_repr(self) -> str:
        """Lay out all the rules for a child's __repr__, one per line."""
        lines = [
            f"  {f.name:<19} : {getattr(self, f.name)!r}\n"
            for f in fields(self)
        ]
        return f"{type(self).__name__}(\n{''.join(lines)})"
