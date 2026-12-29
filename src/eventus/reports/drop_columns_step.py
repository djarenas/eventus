"""
drop_columns_step.py
DropColumnsStep — a cleaning step that dropped columns and kept every row.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eventus.reports.cleaning_step_base import CleaningStep
import eventus.reports.reports_utils as utils

_ERROR_PREFIX = "[DropColumnsStep] Error"

# The printout lists only the first columns. The YAML has all
_MAX_COLUMNS_PRINTED = 5


@dataclass(frozen=True, kw_only=True)
class DropColumnsStep(CleaningStep):
    """
    I am a cleaning step that dropped columns, such as those that the
    semantics does not mention. No row or entity is lost.

    I hold counts and the names of the columns, not data.

    In construction, every argument must be named. I cannot be changed
    afterwards.

    The parent constructor checks for:
      1) a name,
      2) counts that are whole numbers, and that do not grow,
      3) reasons and settings that are dictionaries.
    This level's constructor checks for:
      1) the same rows and entities before and after,
      2) no reasons,
      3) columns_dropped that is a list of text.

    Parameters
    ----------
    name : str
        What this step is about, e.g. 'columns_not_in_semantics'.

    n_rows_in, n_rows_out : int
        Rows before and after this step. They must be the same.

    n_entities_in, n_entities_out : int
        Entities before and after this step. They must be the same.

    columns_dropped : list[str]
        The names of the columns, e.g. ['insurer', 'notes']. Empty if the
        step found nothing.

    reasons : dict[str, int]
        Always empty: reasons are for rows, and I do nothing to them.

    settings : dict[str, Any]
        The settings of the cleaner behind this step, e.g.
        {'drop_columns_not_in_semantics': True}.

    Examples
    --------
    >>> step = DropColumnsStep(
    ...     name="columns_not_in_semantics",
    ...     n_rows_in=95,
    ...     n_rows_out=95,
    ...     n_entities_in=19,
    ...     n_entities_out=19,
    ...     columns_dropped=["insurer", "notes"],
    ... )
    >>> print(step.format_for_report(95, "patients"))
    columns_not_in_semantics
      dropped: 2 columns
        insurer
        notes
      left: 95 rows, 19 patients
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from CleaningStep
    name:           str
    n_rows_in:      int
    n_rows_out:     int
    n_entities_in:  int
    n_entities_out: int
    reasons:        dict[str, int] = field(default_factory=dict)
    settings:       dict[str, Any] = field(default_factory=dict)

    # Populated at this level
    columns_dropped: list[str]

    # What happened to the columns
    ACTION = "dropped"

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
        # reasons are for rows, and no row is affected
        if self.reasons:
            raise ValueError(
                f"{error_prefix}: 'reasons' must be empty, since no row is "
                f"affected, got {self.reasons!r}"
            )
        # the columns are a list of names
        utils.validate_type(
            self.columns_dropped, "columns_dropped", list, error_prefix
        )
        for column in self.columns_dropped:
            if not isinstance(column, str):
                raise TypeError(
                    f"{error_prefix}: 'columns_dropped' must be a list of "
                    f"text, got {type(column).__name__} {column!r}"
                )
        # keep my own list, so nobody else can change it
        object.__setattr__(
            self, "columns_dropped", list(self.columns_dropped)
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def format_for_report(self, n_rows_raw: int, entity_name: str) -> str:
        """
        Lay out this step for a printed report.

        Like my parent, but I count columns instead of rows. If there are
        many, only the first ones are printed, and the YAML has them all.

        Parameters
        ----------
        n_rows_raw : int
            Rows in the raw data. Not used: I have no percentage of rows.

        entity_name : str
            What the entities are, e.g. 'patients'.
        """
        # my parent already says that nothing was found
        if not self.columns_dropped:
            return super().format_for_report(n_rows_raw, entity_name)

        rules     = [f"  rule: {k} = {v}" for k, v in self.settings.items()]
        n_columns = len(self.columns_dropped)
        word      = "column" if n_columns == 1 else "columns"
        names     = [
            f"    {column}"
            for column in self.columns_dropped[:_MAX_COLUMNS_PRINTED]
        ]
        n_more = n_columns - _MAX_COLUMNS_PRINTED
        if n_more > 0:
            names.append(f"    and {n_more} more, see the YAML")
        return "\n".join(
            [
                self.name,
                *rules,
                f"  {self.ACTION}: {n_columns:,} {word}",
                *names,
                f"  left: {utils.format_rows(self.n_rows_out)}, "
                f"{self.n_entities_out:,} {entity_name}",
            ]
        )

    def __repr__(self) -> str:
        return (
            f"DropColumnsStep(\n"
            f"  name     : {self.name!r}\n"
            f"  dropped  : {self.columns_dropped!r}\n"
            f"  rows     : {self.n_rows_in:,}\n"
            f"  entities : {self.n_entities_in:,}\n"
            f"  settings : {self.settings!r}\n"
            f")"
        )
