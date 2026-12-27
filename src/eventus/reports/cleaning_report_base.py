"""
cleaning_report_base.py
CleaningReport — the parent of EpisodesCleaningReport and
EventsCleaningReport.
"""
from __future__ import annotations

import copy
from abc import ABC
from dataclasses import dataclass
from typing import Any

import yaml

from eventus.__about__ import __version__
from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
from eventus.reports.change_step import ChangeStep
from eventus.reports.cleaning_step_base import CleaningStep
from eventus.reports.merge_step import MergeStep
from eventus.reports.rejection_step import RejectionStep
from eventus.semantics.semantics_base import Semantics
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[CleaningReport] Error"


@dataclass(frozen=True, kw_only=True)
class CleaningReport(ABC):
    """
    I am what every cleaning report has in common:
    1) the cleaning steps, in order,
    2) the check that they connect,
    3) the totals,
    4) saving and printing.

    I hold counts, not data. My config says how the data was cleaned, and
    my steps say what happened.

    I am never created directly. A child is about one kind of data, checks
    its semantics and config, and has its own __repr__.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    semantics : Semantics
        What the columns of the cleaned data mean.

    config : CleanerConfig
        The rules that the cleaner followed.

    steps : list[CleaningStep]
        What the cleaner did, in order. A step that found nothing is
        included, so a reader can see that it was checked.

    eventus_version : str
        The version of eventus that cleaned the data. By default, this
        one.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    semantics:       Semantics
    config:          CleanerConfig
    steps:           tuple[CleaningStep, ...]
    eventus_version: str = __version__

    # What was cleaned, in the plural. Each child has its own.
    KIND = ""

    def __post_init__(self) -> None:
        if type(self) is CleaningReport:
            raise TypeError(
                f"{_ERROR_PREFIX}: CleaningReport is a parent class. "
                f"Use EpisodesCleaningReport or EventsCleaningReport."
            )
        # the semantics is one of ours
        utils.validate_type(
            self.semantics, "semantics", Semantics, _ERROR_PREFIX
        )
        # the config is one of ours
        utils.validate_type(
            self.config, "config", CleanerConfig, _ERROR_PREFIX
        )
        # at least one step, and they connect
        self._validate_steps()
        # the version is text
        utils.validate_text(
            self.eventus_version, "eventus_version", _ERROR_PREFIX
        )

        # keep my own copies, so nobody else can change them
        object.__setattr__(self, "semantics", copy.deepcopy(self.semantics))
        object.__setattr__(self, "config", copy.deepcopy(self.config))
        object.__setattr__(self, "steps", tuple(self.steps))

    def _validate_steps(self) -> None:
        """Raise if there are no steps, or they do not connect."""
        if not isinstance(self.steps, (list, tuple)):
            raise TypeError(
                f"{_ERROR_PREFIX}: 'steps' must be a list of cleaning "
                f"steps, got {type(self.steps).__name__}"
            )
        if not self.steps:
            raise ValueError(
                f"{_ERROR_PREFIX}: 'steps' must have at least one step"
            )
        for i, step in enumerate(self.steps):
            utils.validate_type(
                step, f"steps[{i}]", CleaningStep, _ERROR_PREFIX
            )
        # each step starts with what the last one ended with
        for last, step in zip(self.steps, self.steps[1:]):
            for what in ("rows", "entities"):
                utils.validate_same(
                    getattr(step, f"{what}_in"),
                    f"{what}_in of step {step.name}",
                    getattr(last, f"{what}_out"),
                    f"{what}_out of step {last.name}",
                    _ERROR_PREFIX,
                )

    # ── Totals ────────────────────────────────────────────────────────────

    @property
    def rows_in(self) -> int:
        """Rows before cleaning."""
        return self.steps[0].rows_in

    @property
    def rows_out(self) -> int:
        """Rows after cleaning."""
        return self.steps[-1].rows_out

    @property
    def entities_in(self) -> int:
        """Entities before cleaning."""
        return self.steps[0].entities_in

    @property
    def entities_out(self) -> int:
        """Entities after cleaning."""
        return self.steps[-1].entities_out

    @property
    def entities_lost(self) -> int:
        """Entities with no rows left after cleaning."""
        return self.entities_in - self.entities_out

    @property
    def rows_rejected(self) -> int:
        """Rows removed, in all steps."""
        return self._count_rows_affected(RejectionStep)

    @property
    def rows_merged(self) -> int:
        """Rows combined into others, in all steps."""
        return self._count_rows_affected(MergeStep)

    @property
    def rows_changed(self) -> int:
        """Rows changed, in all steps. Changed in two steps counts twice."""
        return self._count_rows_affected(ChangeStep)

    def _count_rows_affected(self, kind: type[CleaningStep]) -> int:
        """Add up the rows affected by one kind of step."""
        return sum(s.rows_affected for s in self.steps if isinstance(s, kind))

    # ── Saving ────────────────────────────────────────────────────────────

    def convert_to_dict(self) -> dict[str, Any]:
        """
        Convert this report to a dictionary: what was cleaned, the totals,
        the config, and the steps.
        """
        return {
            "report":          type(self).__name__,
            "eventus_version": self.eventus_version,
            "identity":        self.semantics.identity,
            "entity_name":     self.semantics.entity_name,
            "rows_in":         self.rows_in,
            "rows_rejected":   self.rows_rejected,
            "rows_merged":     self.rows_merged,
            "rows_changed":    self.rows_changed,
            "rows_out":        self.rows_out,
            "entities_in":     self.entities_in,
            "entities_out":    self.entities_out,
            "config":          self.config.convert_to_dict(),
            "steps":           [s.convert_to_dict() for s in self.steps],
        }

    def save_to_yaml(self, path) -> None:
        """
        Save this report to a YAML file.

        Parameters
        ----------
        path : str | pathlib.Path
            Where to write the file.
        """
        # to text first, so a failure does not leave half a file
        text = yaml.safe_dump(
            self.convert_to_dict(), sort_keys=False, allow_unicode=True
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    # ── Printing ──────────────────────────────────────────────────────────

    def print_report(self) -> None:
        """Print what each step did, and the totals."""
        print(self._format_report())

    def _format_report(self) -> str:
        """Lay out the report as text, one step at a time."""
        title = f"{self.KIND.capitalize()} cleaning report"
        if self.semantics.identity:
            title += f": {self.semantics.identity}"

        # the numbers line up, whatever their size and the names' lengths
        entity_name = self.semantics.entity_name
        wide_name   = max(len(step.name) for step in self.steps)
        wide_rows   = max(len("rows"), len(f"-{self.rows_in:,}"))
        wide_entity = max(len(entity_name), len(f"-{self.entities_in:,}"))

        def lay_out(name, action, rows, percent, entities) -> str:
            return (
                f"{name:<{wide_name + 2}}  {action:<8}  "
                f"{rows:>{wide_rows}}  {percent:>6}  "
                f"{entities:>{wide_entity}}"
            ).rstrip()

        lines = [
            title,
            lay_out("", "", "rows", "", entity_name),
            lay_out("In", "", f"{self.rows_in:,}", "",
                    f"{self.entities_in:,}"),
        ]
        for step in self.steps:
            # a minus only where rows are gone
            sign = "-" if step.rows_out < step.rows_in else ""
            lost = f"-{step.entities_lost:,}" if step.entities_lost else ""
            lines.append(
                lay_out(
                    f"  {step.name}",
                    step.ACTION,
                    f"{sign}{step.rows_affected:,}",
                    utils.format_percent(step.rows_affected, self.rows_in),
                    lost,
                )
            )
            lines += [f"    {k}: {v:,}" for k, v in step.reasons.items()]
            lines += [f"    with {k}: {v}" for k, v in step.settings.items()]
        lines += [
            lay_out(
                "Out",
                "",
                f"{self.rows_out:,}",
                utils.format_percent(self.rows_out, self.rows_in),
                f"{self.entities_out:,}",
            ),
            "",
            f"Rejected {self.rows_rejected:,}, merged {self.rows_merged:,}, "
            f"changed {self.rows_changed:,}",
        ]
        # say why the reasons can add up to more than the rows
        if any(sum(s.reasons.values()) > s.rows_affected for s in self.steps):
            lines.append("A row with two reasons is counted under each.")
        if self.rows_in == 0:
            lines.append("There were no rows to clean.")
        elif self.rows_out == 0:
            lines.append("No rows are left. The reasons are listed above.")
        return "\n".join(lines)

    def _format_repr(self) -> str:
        """Lay out this report for a child's __repr__, one item per line."""
        return (
            f"{type(self).__name__}(\n"
            f"  identity : {self.semantics.identity!r}\n"
            f"  steps    : {len(self.steps)}\n"
            f"  rows     : {self.rows_in:,} -> {self.rows_out:,}\n"
            f"  entities : {self.entities_in:,} -> {self.entities_out:,}\n"
            f")"
        )
