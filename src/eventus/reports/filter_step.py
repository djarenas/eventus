"""
filter_step.py
FilterStep — a step that left rows out because they are not in the study.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eventus.reports.cleaning_step_base import CleaningStep
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[FilterStep] Error"


@dataclass(frozen=True, kw_only=True)
class FilterStep(CleaningStep):
    """
    I am a step that left rows out because they are not part of the study.

    Examples of rows left out may be visits outside the analysis period,
    or an event outside of the scope (e.g. a software update on analysis
    of failure events).

    Entries that had something wrong belong in RejectionStep objects.

    Filtering can lose entities: those with no rows left. My job is to help
    reporting keep track of these.

    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    name : str
        What this step is about: the filter, e.g. 'keep_dates'.

    n_rows_in, n_rows_out : int
        Rows before and after this step.

    n_entities_in, n_entities_out : int
        Entities before and after this step.

    reasons : dict[str, int]
        Rows per reason. Every row that was left out has exactly one, so
        these add up to n_rows_affected.

    settings : dict[str, Any]
        What the filter was asked for, e.g. {'start': '2022-01-01'}.

    Examples
    --------
    >>> step = FilterStep(
    ...     name="keep_dates",
    ...     n_rows_in=95,
    ...     n_rows_out=80,
    ...     n_entities_in=19,
    ...     n_entities_out=17,
    ...     reasons={"before": 9, "after": 6},
    ...     settings={"start": "2022-01-01", "end": "2022-12-31"},
    ... )
    >>> step.n_rows_affected
    15
    >>> step.n_entities_lost
    2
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
    ACTION = "left out"

    def __post_init__(self) -> None:
        # Parent constructor: name, counts, reasons, and settings
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e
        # from here on, errors say which step
        error_prefix = f"{_ERROR_PREFIX}: in step {self.name!r}"

        # every row that was left out has exactly one reason
        utils.validate_same(
            sum(self.reasons.values()), "the sum of the reasons",
            self.n_rows_affected, "n_rows_affected", error_prefix,
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return self._format_repr()
