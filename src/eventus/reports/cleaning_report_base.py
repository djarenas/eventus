"""
cleaning_report_base.py
CleaningReport — the parent of IntervalsCleaningReport and
EventsCleaningReport.
"""
from __future__ import annotations

import copy
from abc import ABC
from dataclasses import dataclass
from typing import Any

import yaml

from eventus.__about__ import __version__
import eventus.contracts as contracts
from eventus.semantics.semantics_base import Semantics
from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
import eventus.reports.reports_utils as utils
from eventus.reports.change_step import ChangeStep
from eventus.reports.cleaning_step_base import CleaningStep
from eventus.reports.merge_step import MergeStep
from eventus.reports.rejection_step import RejectionStep

_ERROR_PREFIX = "[CleaningReport] Error"


@dataclass(frozen=True, kw_only=True)
class CleaningReport(ABC):
    """
    I am what every cleaning report has in common:
    1) the cleaning steps, in order,
    2) the check that they belong here and connect,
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

    # The cleaning steps allowed for any CleaningReport object.
    # Child classes can add further ones specific to them.
    STEP_NAMES = contracts.CLEANING_STEPS

    def __post_init__(self) -> None:
        if type(self) is CleaningReport:
            raise TypeError(
                f"{_ERROR_PREFIX}: CleaningReport is a parent class. "
                f"Use EpisodesCleaningReport, EventsCleaningReport, or "
                f"AnalysisPeriodsCleaningReport."
            )
        # the semantics is a Semantics object
        utils.validate_type(
            self.semantics, "semantics", Semantics, _ERROR_PREFIX
        )
        # the config is a CleanerConfig object
        utils.validate_type(
            self.config, "config", CleanerConfig, _ERROR_PREFIX
        )
        # at least one step, they belong here, and they connect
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
        """Raise if no steps, one does not belong, or they do not connect."""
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
            # this kind of data has that step
            if step.name not in self.STEP_NAMES:
                raise ValueError(
                    f"{_ERROR_PREFIX}: {step.name!r} is not a step in "
                    f"cleaning {self.KIND}. The steps are: "
                    f"{', '.join(self.STEP_NAMES)}"
                )
        # each step starts with what the last one ended with
        for last, step in zip(self.steps, self.steps[1:]):
            for what in ("rows", "entities"):
                utils.validate_same(
                    getattr(step, f"n_{what}_in"),
                    f"n_{what}_in of step {step.name}",
                    getattr(last, f"n_{what}_out"),
                    f"n_{what}_out of step {last.name}",
                    _ERROR_PREFIX,
                )

    # ── Totals ────────────────────────────────────────────────────────────

    @property
    def n_rows_in(self) -> int:
        """Rows before cleaning."""
        return self.steps[0].n_rows_in

    @property
    def n_rows_out(self) -> int:
        """Rows after cleaning."""
        return self.steps[-1].n_rows_out

    @property
    def n_entities_in(self) -> int:
        """Entities before cleaning."""
        return self.steps[0].n_entities_in

    @property
    def n_entities_out(self) -> int:
        """Entities after cleaning."""
        return self.steps[-1].n_entities_out

    @property
    def n_entities_lost(self) -> int:
        """Entities with no rows left after cleaning."""
        return self.n_entities_in - self.n_entities_out

    @property
    def n_rows_rejected(self) -> int:
        """Rows removed, in all steps."""
        return self._count_rows_affected(RejectionStep)

    @property
    def n_rows_merged(self) -> int:
        """Rows combined into others, in all steps."""
        return self._count_rows_affected(MergeStep)

    @property
    def n_rows_changed(self) -> int:
        """Rows changed, in all steps. Changed in two steps counts twice."""
        return self._count_rows_affected(ChangeStep)

    def _count_rows_affected(self, kind: type[CleaningStep]) -> int:
        """Add up the rows affected by one kind of step."""
        return sum(
            step.n_rows_affected
            for step in self.steps
            if isinstance(step, kind)
        )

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
            "n_rows_in":       self.n_rows_in,
            "n_rows_rejected": self.n_rows_rejected,
            "n_rows_merged":   self.n_rows_merged,
            "n_rows_changed":  self.n_rows_changed,
            "n_rows_out":      self.n_rows_out,
            "n_entities_in":   self.n_entities_in,
            "n_entities_out":  self.n_entities_out,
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

        # with no name given, the entities are called by their column
        entity_name = self.semantics.entity_name
        if entity_name == self.semantics.entity_id_col:
            entity_name = f"unique {entity_name}"

        percent = utils.format_percent(self.n_rows_out, self.n_rows_in)
        of_raw  = f" ({percent} of raw data)" if percent else ""
        totals  = [
            f"clean data: {utils.format_rows(self.n_rows_out)}{of_raw}, "
            f"{self.n_entities_out:,} {entity_name}",
            f"total: {self.n_rows_rejected:,} rejected, "
            f"{self.n_rows_changed:,} changed, "
            f"{self.n_rows_merged:,} merged",
        ]
        # say why the reasons can add up to more than the rows
        if any(
            sum(step.reasons.values()) > step.n_rows_affected
            for step in self.steps
        ):
            totals.append("A row with two reasons is counted under each.")
        if self.n_rows_in == 0:
            totals.append("There were no rows to clean.")
        elif self.n_rows_out == 0:
            totals.append("No rows are left. The reasons are listed above.")

        # a blank line between blocks
        return "\n\n".join(
            [
                title,
                f"raw data: {utils.format_rows(self.n_rows_in)}, "
                f"{self.n_entities_in:,} {entity_name}",
                *[
                    step.format_for_report(self.n_rows_in, entity_name)
                    for step in self.steps
                ],
                "\n".join(totals),
            ]
        )

    def _format_repr(self) -> str:
        """Lay out this report for a child's __repr__, one item per line."""
        return (
            f"{type(self).__name__}(\n"
            f"  identity : {self.semantics.identity!r}\n"
            f"  steps    : {len(self.steps)}\n"
            f"  rows     : {self.n_rows_in:,} -> {self.n_rows_out:,}\n"
            f"  entities : {self.n_entities_in:,} -> "
            f"{self.n_entities_out:,}\n"
            f")"
        )
