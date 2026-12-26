"""
cleaning_step_base.py
CleaningStep — the parent of RejectionStep, MergeStep, and ChangeStep.
"""
from __future__ import annotations

import copy
from abc import ABC
from dataclasses import dataclass, field, fields
from typing import Any

import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[CleaningStep] Error"


@dataclass(frozen=True, kw_only=True)
class CleaningStep(ABC):
    """
    I am what every cleaning step has in common: 1) how many rows and
    entities went in and came out, 2) the validation of those counts,
    3) the reasons, and 4) the settings behind them.
    I hold counts, not data. I know nothing about the other steps; a
    cleaning report puts us in order.

    I am never created directly. A child says what happened to the rows,
    checks that the counts agree with it, and has its own __repr__.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    name : str
        What this step is about, e.g. 'date_limits'.

    rows_in, rows_out : int
        Rows before and after this step.

    entities_in, entities_out : int
        Entities before and after this step.

    reasons : dict[str, int]
        Rows per reason. A row counts under each reason it has, so these
        can add up to more than rows_affected.

    settings : dict[str, Any]
        The settings of the cleaner behind this step, e.g.
        {'date_floor': '2010-01-01'}.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    name:         str
    rows_in:      int
    rows_out:     int
    entities_in:  int
    entities_out: int
    reasons:      dict[str, int] = field(default_factory=dict)
    settings:     dict[str, Any] = field(default_factory=dict)

    # What happened to the rows. Each child has its own.
    ACTION = ""

    def __post_init__(self) -> None:
        if type(self) is CleaningStep:
            raise TypeError(
                f"{_ERROR_PREFIX}: CleaningStep is a parent class. "
                f"Use RejectionStep, MergeStep, or ChangeStep."
            )
        # the step has a name
        utils.validate_text(self.name, "name", _ERROR_PREFIX)
        # from here on, errors say which step
        error_prefix = f"{_ERROR_PREFIX}: in step {self.name!r}"

        # every count is a whole number, zero or more
        counts = ("rows_in", "rows_out", "entities_in", "entities_out")
        for name in counts:
            utils.validate_count(getattr(self, name), name, error_prefix)
        # no rows or entities appear out of nowhere
        utils.validate_not_more(
            self.rows_out, "rows_out", self.rows_in, "rows_in", error_prefix
        )
        utils.validate_not_more(
            self.entities_out, "entities_out",
            self.entities_in, "entities_in", error_prefix,
        )
        # each entity has at least one row
        utils.validate_not_more(
            self.entities_in, "entities_in",
            self.rows_in, "rows_in", error_prefix,
        )
        utils.validate_not_more(
            self.entities_out, "entities_out",
            self.rows_out, "rows_out", error_prefix,
        )
        # reasons and settings are dictionaries, and reasons are counted
        utils.validate_mapping(self.reasons, "reasons", error_prefix)
        utils.validate_mapping(self.settings, "settings", error_prefix)
        for reason, count in self.reasons.items():
            utils.validate_count(count, reason, error_prefix)

        # keep plain integers: pandas counts cannot be saved to YAML
        for name in counts:
            object.__setattr__(self, name, int(getattr(self, name)))
        # keep my own dictionaries, so nobody else can change them
        object.__setattr__(
            self, "reasons", {k: int(v) for k, v in self.reasons.items()}
        )
        object.__setattr__(self, "settings", copy.deepcopy(self.settings))

    # ── Convenience properties ────────────────────────────────────────────

    @property
    def rows_affected(self) -> int:
        """Rows that this step did something to."""
        return self.rows_in - self.rows_out

    @property
    def entities_lost(self) -> int:
        """Entities with no rows left after this step."""
        return self.entities_in - self.entities_out

    # ── Saving ────────────────────────────────────────────────────────────

    def convert_to_dict(self) -> dict[str, Any]:
        """
        Convert this step to a dictionary: the action, then my parameters.

        Empty reasons and settings are left out.
        """
        out: dict[str, Any] = {"action": self.ACTION}
        for f in fields(self):
            val = getattr(self, f.name)
            if f.name in ("reasons", "settings") and not val:
                continue
            out[f.name] = copy.deepcopy(val)
        return out

    # ── Printing ──────────────────────────────────────────────────────────

    def _format_repr(self) -> str:
        """Lay out this step for a child's __repr__, one item per line."""
        return (
            f"{type(self).__name__}(\n"
            f"  name     : {self.name!r}\n"
            f"  {self.ACTION:<9}: {self.rows_affected:,} rows\n"
            f"  rows     : {self.rows_in:,} -> {self.rows_out:,}\n"
            f"  entities : {self.entities_in:,} -> {self.entities_out:,}\n"
            f"  reasons  : {self.reasons!r}\n"
            f"  settings : {self.settings!r}\n"
            f")"
        )
