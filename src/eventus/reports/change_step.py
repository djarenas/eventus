"""
change_step.py
ChangeStep — a cleaning step that changed values and kept every row.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eventus.reports.cleaning_step_base import CleaningStep
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[ChangeStep] Error"


@dataclass(frozen=True, kw_only=True)
class ChangeStep(CleaningStep):
    """
    I am a cleaning step that changed values, such as fixing causality by
    swapping a start and an end. No row or entity is lost.

    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    name : str
        What this step is about, e.g. 'causality'.

    n_rows_in, n_rows_out : int
        Rows before and after this step. They must be the same.

    n_entities_in, n_entities_out : int
        Entities before and after this step. They must be the same.

    n_rows_changed : int
        Rows that were changed.

    reasons : dict[str, int]
        Rows per reason. A row counts under each reason it has, so these
        can add up to more than n_rows_affected.
        Every changed row needs a reason.

    settings : dict[str, Any]
        The settings of the cleaner behind this step, e.g.
        {'causality_errors': 'swap'}.

    Examples
    --------
    >>> step = ChangeStep(
    ...     name="causality",
    ...     n_rows_in=80,
    ...     n_rows_out=80,
    ...     n_entities_in=19,
    ...     n_entities_out=19,
    ...     n_rows_changed=7,
    ...     reasons={"end_before_start_swapped": 7},
    ... )
    >>> step.n_rows_affected
    7
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleaningStep
    name:           str
    n_rows_in:      int
    n_rows_out:     int
    n_entities_in:  int
    n_entities_out: int
    reasons:        dict[str, int]
    settings:       dict[str, Any] = field(default_factory=dict)

    # Populated at this level
    n_rows_changed: int

    # What happened to the rows
    ACTION = "changed"

    def __post_init__(self) -> None:
        # Parent constructor: name, counts, reasons, and settings
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e
        # from here on, errors say which step
        error_prefix = f"{_ERROR_PREFIX}: in step {self.name!r}"

        # no row or entity is lost
        utils.validate_same(
            self.n_rows_out, "n_rows_out",
            self.n_rows_in, "n_rows_in", error_prefix,
        )
        utils.validate_same(
            self.n_entities_out, "n_entities_out",
            self.n_entities_in, "n_entities_in", error_prefix,
        )
        # the changed rows are a whole number, and among the rows we have
        utils.validate_count(
            self.n_rows_changed, "n_rows_changed", error_prefix
        )
        utils.validate_not_more(
            self.n_rows_changed, "n_rows_changed",
            self.n_rows_in, "n_rows_in", error_prefix,
        )
        # every changed row has a reason
        utils.validate_reasons(
            self.reasons, self.n_rows_affected, error_prefix
        )
        # keep a plain integer, as my parent does
        object.__setattr__(
            self, "n_rows_changed", int(self.n_rows_changed)
        )

    # ── Convenience properties ────────────────────────────────────────────

    @property
    def n_rows_affected(self) -> int:
        """Rows that were changed. Unlike my siblings, I keep every row."""
        return self.n_rows_changed

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
