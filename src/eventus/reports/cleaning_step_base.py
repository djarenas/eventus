"""
cleaning_step_base.py
CleaningStep — the parent of RejectionStep, MergeStep, ChangeStep,
DropColumnsStep, and FilterStep.
"""
from __future__ import annotations

import copy
from abc import ABC
from dataclasses import dataclass, field, fields
from typing import Any

import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[CleaningStep] Error"

# The printout lists only the reasons with the most rows. The YAML has all
_MAX_REASONS_PRINTED = 5


@dataclass(frozen=True, kw_only=True)
class CleaningStep(ABC):
    """
    I am what every cleaning step has in common: 1) how many rows and
    entities went in and came out, 2) the validation of those counts,
    3) the reasons, and 4) the settings behind them.
    I hold counts, not data. I know nothing about the other steps; a
    cleaning report puts us in order.

    I am never created directly. A child says what happened to the rows,
    checks that the counts and the reasons agree with it, and has its own
    __repr__. It can add details of its own to the printout.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    name : str
        What this step is about, e.g. 'date_limits'.

    n_rows_in, n_rows_out : int
        Rows before and after this step.

    n_entities_in, n_entities_out : int
        Entities before and after this step.

    reasons : dict[str, int]
        Rows per reason. Every affected row has one. Empty if the step
        found nothing.

    settings : dict[str, Any]
        The settings of the cleaner behind this step, e.g.
        {'date_floor': '2010-01-01'}.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    name:           str
    n_rows_in:      int
    n_rows_out:     int
    n_entities_in:  int
    n_entities_out: int
    reasons:        dict[str, int]
    settings:       dict[str, Any] = field(default_factory=dict)

    # What happened to the rows. Each child class has its own.
    ACTION = ""

    def __post_init__(self) -> None:
        if type(self) is CleaningStep:
            raise TypeError(
                f"{_ERROR_PREFIX}: CleaningStep is an abstract class; "
                f"use one of the child classes: e.g. RejectionStep, "
                f"MergeStep, ChangeStep, DropColumnsStep, or FilterStep."
            )
        # the step has a name
        utils.validate_text(self.name, "name", _ERROR_PREFIX)

        # from here on, errors say which step
        error_prefix = f"{_ERROR_PREFIX}: in step {self.name!r}"

        # every count is a whole number, zero or more
        counts = (
            "n_rows_in", "n_rows_out", "n_entities_in", "n_entities_out"
        )
        for name in counts:
            utils.validate_count(getattr(self, name), name, error_prefix)
        # no rows or entities appear out of nowhere
        utils.validate_not_more(
            self.n_rows_out, "n_rows_out",
            self.n_rows_in, "n_rows_in", error_prefix,
        )
        utils.validate_not_more(
            self.n_entities_out, "n_entities_out",
            self.n_entities_in, "n_entities_in", error_prefix,
        )
        # each entity has at least one row
        utils.validate_not_more(
            self.n_entities_in, "n_entities_in",
            self.n_rows_in, "n_rows_in", error_prefix,
        )
        utils.validate_not_more(
            self.n_entities_out, "n_entities_out",
            self.n_rows_out, "n_rows_out", error_prefix,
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
    def n_rows_affected(self) -> int:
        """Rows that this step did something to."""
        return self.n_rows_in - self.n_rows_out

    @property
    def n_entities_lost(self) -> int:
        """Entities with no rows left after this step."""
        return self.n_entities_in - self.n_entities_out

    # ── Saving ────────────────────────────────────────────────────────────

    def convert_to_dict(self) -> dict[str, Any]:
        """
        Convert this step to a dictionary: the action, then my parameters.

        Empty dictionaries are left out.
        """
        out: dict[str, Any] = {"action": self.ACTION}
        for f in fields(self):
            val = getattr(self, f.name)
            if isinstance(val, dict) and not val:
                continue
            out[f.name] = copy.deepcopy(val)
        return out

    # ── Printing ──────────────────────────────────────────────────────────

    def format_for_report(self, n_rows_raw: int, entity_name: str) -> str:
        """
        Lay out this step for a printed report.

        The printout is a summary: whatever is cut short says so, and the
        YAML has everything. A step that found nothing still says its
        rules. If it has none, it takes one line.

        Parameters
        ----------
        n_rows_raw : int
            Rows in the raw data, for the percentage.

        entity_name : str
            What the entities are, e.g. 'patients'.
        """
        rules = [f"  rule: {k} = {v}" for k, v in self.settings.items()]
        if self.n_rows_affected == 0:
            if not rules:
                return f"{self.name}: none found"
            return "\n".join([self.name, *rules, "  none found"])
        rows    = utils.format_rows(self.n_rows_affected)
        percent = utils.format_percent(self.n_rows_affected, n_rows_raw)
        return "\n".join(
            [
                self.name,
                *rules,
                f"  {self.ACTION}: {rows} ({percent} of raw data)",
                *self._format_reasons(),
                *self._format_details(),
                f"  left: {utils.format_rows(self.n_rows_out)}, "
                f"{self.n_entities_out:,} {entity_name}",
            ]
        )

    def _format_reasons(self) -> list[str]:
        """One line per reason, those with the most rows first."""
        reasons = sorted(self.reasons.items(), key=lambda item: -item[1])
        lines   = [
            f"    {reason}: {count:,}"
            for reason, count in reasons[:_MAX_REASONS_PRINTED]
        ]
        n_more = len(reasons) - _MAX_REASONS_PRINTED
        if n_more > 0:
            lines.append(f"    and {n_more} more, see the YAML")
        return lines

    def _format_details(self) -> list[str]:
        """Lines that only one child has. None, unless it says so."""
        return []

    def _format_repr(self) -> str:
        """Lay out this step for a child's __repr__, one item per line."""
        return (
            f"{type(self).__name__}(\n"
            f"  name     : {self.name!r}\n"
            f"  {self.ACTION:<9}: {self.n_rows_affected:,} rows\n"
            f"  rows     : {self.n_rows_in:,} -> {self.n_rows_out:,}\n"
            f"  entities : {self.n_entities_in:,} -> "
            f"{self.n_entities_out:,}\n"
            f"  reasons  : {self.reasons!r}\n"
            f"  settings : {self.settings!r}\n"
            f")"
        )
