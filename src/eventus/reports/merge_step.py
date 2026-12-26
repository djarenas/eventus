"""
merge_step.py
MergeStep — a cleaning step that combined rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eventus.reports.cleaning_step_base import CleaningStep
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[MergeStep] Error"


@dataclass(frozen=True, kw_only=True)
class MergeStep(CleaningStep):
    """
    I am a cleaning step that combined rows into others, such as two
    hospital stays one day apart. No entity is lost.
    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    name : str
        What this step is about, e.g. 'merge'.

    rows_in, rows_out : int
        Rows before and after this step.

    entities_in, entities_out : int
        Entities before and after this step. They must be the same.

    reasons : dict[str, int]
        Rows per reason. A row counts under each reason it has, so these
        can add up to more than rows_affected.
        Optional. If given, every merged row needs one.

    settings : dict[str, Any]
        The settings of the cleaner behind this step, e.g.
        {'meaningful_gap_days': 1}.

    Examples
    --------
    >>> step = MergeStep(
    ...     name="merge",
    ...     rows_in=95,
    ...     rows_out=80,
    ...     entities_in=19,
    ...     entities_out=19,
    ...     settings={"meaningful_gap_days": 1},
    ... )
    >>> step.rows_affected
    15
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleaningStep
    name:         str
    rows_in:      int
    rows_out:     int
    entities_in:  int
    entities_out: int
    reasons:      dict[str, int] = field(default_factory=dict)
    settings:     dict[str, Any] = field(default_factory=dict)

    # Populated at this level: none

    # What happened to the rows
    ACTION = "merged"

    def __post_init__(self) -> None:
        # Parent constructor: name, counts, reasons, and settings
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e
        # from here on, errors say which step
        error_prefix = f"{_ERROR_PREFIX}: in step {self.name!r}"

        # no entity is lost
        utils.validate_same(
            self.entities_out, "entities_out",
            self.entities_in, "entities_in", error_prefix,
        )
        # if given, the reasons explain every merged row
        if self.reasons:
            utils.validate_reasons(
                self.reasons, self.rows_affected, error_prefix
            )


    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
