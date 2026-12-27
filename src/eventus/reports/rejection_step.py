"""
rejection_step.py
RejectionStep — a cleaning step that removed rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eventus.reports.cleaning_step_base import CleaningStep
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[RejectionStep] Error"


@dataclass(frozen=True, kw_only=True)
class RejectionStep(CleaningStep):
    """
    I am a cleaning step that removed rows, such as those with no date.
    I am the only step that can lose entities: those with no rows left.

    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    name : str
        What this step is about, e.g. 'missing_dates'.

    n_rows_in, n_rows_out : int
        Rows before and after this step.

    n_entities_in, n_entities_out : int
        Entities before and after this step.

    reasons : dict[str, int]
        Rows per reason. A row counts under each reason it has, so these
        can add up to more than n_rows_affected.
        Every rejected row needs a reason.

    settings : dict[str, Any]
        The settings of the cleaner behind this step, e.g.
        {'date_floor': '2010-01-01'}.

    Examples
    --------
    >>> step = RejectionStep(
    ...     name="missing_dates",
    ...     n_rows_in=100,
    ...     n_rows_out=95,
    ...     n_entities_in=20,
    ...     n_entities_out=19,
    ...     reasons={"null_start_date": 3, "null_end_date": 4},
    ... )
    >>> step.n_rows_affected
    5
    >>> step.n_entities_lost
    1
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

    # Populated at this level: none

    # What happened to the rows
    ACTION = "rejected"

    def __post_init__(self) -> None:
        # Parent constructor: name, counts, reasons, and settings
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e
        # from here on, errors say which step
        error_prefix = f"{_ERROR_PREFIX}: in step {self.name!r}"

        # every rejected row has a reason
        utils.validate_reasons(
            self.reasons, self.n_rows_affected, error_prefix
        )


    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
