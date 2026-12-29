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
    hospitalizations one day apart. No entity is lost.

    I hold counts, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    Parameters
    ----------
    name : str
        What this step is about, e.g. 'close_in_time'.

    n_rows_in, n_rows_out : int
        Rows before and after this step.

    n_entities_in, n_entities_out : int
        Entities before and after this step. They must be the same.

    reasons : dict[str, int]
        Rows per reason. Every merged row has exactly one, so these add
        up to n_rows_affected.

    reasons_by_column : dict[str, dict[str, dict[str, int]]]
        For each also_defined_by column, and each of its values, the rows
        per reason, e.g. {'hospital_id': {'A': {'overlapping': 12}}}. The
        values of each column add up to reasons. Empty if there are no
        such columns.
        Each column is counted on its own. Combinations of columns, such
        as hospital A and the ICU together, could be added in a later
        version if there is demand for them.

    incomplete_by_column : dict[str, int]
        For each column, the merged rows where some of the values were
        missing, e.g. {'bmi': 1}. The number that comes out looks like any
        other, so this is the only place that says it. Empty if there are
        none.

    settings : dict[str, Any]
        The settings of the cleaner behind this step, e.g.
        {'meaningful_gap_days': 1}.

    Examples
    --------
    >>> step = MergeStep(
    ...     name="close_in_time",
    ...     n_rows_in=95,
    ...     n_rows_out=80,
    ...     n_entities_in=19,
    ...     n_entities_out=19,
    ...     reasons={"overlapping": 9, "same_day": 6},
    ...     settings={"meaningful_gap_days": 1},
    ... )
    >>> step.n_rows_affected
    15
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
    reasons_by_column: dict[str, dict[str, dict[str, int]]] = field(
        default_factory=dict
    )
    incomplete_by_column: dict[str, int] = field(default_factory=dict)

    # What happened to the rows
    ACTION = "merged"

    def __post_init__(self) -> None:
        # Parent constructor: name, counts, reasons, and settings
        try:
            super().__post_init__()
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # From here on, errors say which step
        error_prefix = f"{_ERROR_PREFIX}: in step {self.name!r}"

        # no entity is lost
        utils.validate_same(
            self.n_entities_out, "n_entities_out",
            self.n_entities_in, "n_entities_in", error_prefix,
        )
        # every merged row has exactly one reason
        utils.validate_same(
            sum(self.reasons.values()), "the sum of the reasons",
            self.n_rows_affected, "n_rows_affected", error_prefix,
        )
        # the values of each column add up to the reasons
        utils.validate_reasons_by_column(
            self.reasons_by_column, self.reasons, error_prefix
        )
        # each incomplete row has at least one that was merged into it
        utils.validate_mapping(
            self.incomplete_by_column, "incomplete_by_column", error_prefix
        )
        for column, count in self.incomplete_by_column.items():
            where = f"incomplete {column}"
            utils.validate_count(count, where, error_prefix)
            utils.validate_not_more(
                count, where, self.n_rows_affected, "n_rows_affected",
                error_prefix,
            )
        # keep my own dictionaries with plain integers, as my parent does
        object.__setattr__(
            self,
            "incomplete_by_column",
            {k: int(v) for k, v in self.incomplete_by_column.items()},
        )
        object.__setattr__(
            self,
            "reasons_by_column",
            {
                column: {
                    value: {k: int(v) for k, v in reasons.items()}
                    for value, reasons in values.items()
                }
                for column, values in self.reasons_by_column.items()
            },
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def _format_details(self) -> list[str]:
        """
        One line per column with something missing, and one per column with
        how many of its values had merges.

        The values themselves are not printed: there can be hundreds, and
        a value with one merge could point to a person.
        """
        lines = []
        for column, count in self.incomplete_by_column.items():
            word = "row" if count == 1 else "rows"
            lines.append(f"  incomplete: {column} in {count:,} merged {word}")
        for column, values in self.reasons_by_column.items():
            n_values = sum(any(r.values()) for r in values.values())
            word     = "value" if n_values == 1 else "values"
            lines.append(f"  by {column}: {n_values:,} {word}, see the YAML")
        return lines

    def __repr__(self) -> str:
        return self._format_repr()
