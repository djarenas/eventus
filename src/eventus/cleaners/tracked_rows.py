"""
tracked_rows.py
TrackedRows — the rows being cleaned, with a record of what happens to
each one.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from eventus.reports.change_step import ChangeStep
from eventus.reports.cleaning_step_base import CleaningStep
from eventus.reports.drop_columns_step import DropColumnsStep
from eventus.reports.merge_step import MergeStep
from eventus.reports.rejection_step import RejectionStep
from eventus.semantics.semantics_base import Semantics

_ERROR_PREFIX = "[TrackedRows] Error"


class TrackedRows:
    """
    I am the rows being cleaned, and I record everything that happens to
    me.

    I exist only while a cleaner cleans. The cleaner knows the rules; I
    know the rows. When it is done, my steps become its report, and my log
    becomes its log.

    Rows are only rejected, changed, or merged through my methods. Each
    one updates my data, my steps, and my log together, or none of them if
    something is wrong, so they always agree. Turning text into real dates
    is not a change, and is not recorded. Dropping columns is one of my
    steps too, but it is not in the log: nothing happened to any one row.

    Parameters
    ----------
    data : pd.DataFrame
        The raw data. I keep my own copy, whose index is the position of
        each row in the original: 0, 1, 2...

    semantics : Semantics
        What the columns of data mean. I use it to count entities, and to
        count merges for each also_defined_by column.

    Examples
    --------
    >>> import pandas as pd
    >>> from eventus import EventSemantics
    >>> visits = pd.DataFrame(
    ...     {"patient_id": [1, 2], "visit": [None, "2022-01-05"]}
    ... )
    >>> semantics = EventSemantics(
    ...     entity_id_col="patient_id", date_col="visit"
    ... )
    >>> rows = TrackedRows(visits, semantics)
    >>> rows.reject("missing_dates", {"null_date": rows.data["visit"].isna()})
    >>> len(rows.data)
    1
    >>> rows.steps[0].n_rows_affected
    1
    >>> rows.log[["original_row", "action", "reason"]].values.tolist()
    [[0, 'rejected', 'null_date']]
    """

    # ── Attributes ───────────────────────────────────────────────────────
    data:      pd.DataFrame        # the rows left; the index is original_row
    semantics: Semantics           # column mappings
    steps:     list[CleaningStep]  # what was done so far, in counts
    log:       pd.DataFrame        # what was done so far, row by row

    # -- Main constructor ---
    def __init__(self, data: pd.DataFrame, semantics: Semantics) -> None:
        self.data      = data.copy(deep=True).reset_index(drop=True)
        self.semantics = semantics
        self.steps     = []
        self.log       = self._build_log("", "", self.data.index[:0], "")

    # ── What can happen to the rows ───────────────────────────────────────

    def reject(
        self,
        name:     str,
        reasons:  dict[str, pd.Series],
        settings: dict[str, Any] | None = None,
    ) -> None:
        """
        Take rows out, and record it.

        Parameters
        ----------
        name : str
            The name of the step, e.g. 'missing_dates'.

        reasons : dict[str, pd.Series]
            For each reason, True for the rows to take out. A row can have
            several reasons.

        settings : dict[str, Any] | None
            The settings of the cleaner behind this step.
        """
        rejected = self._find_rows(reasons)
        new_data = self.data[~rejected].copy()
        step     = RejectionStep(
            name=name,
            **self._count(self.data, new_data),
            reasons=self._count_reasons(reasons),
            settings=settings or {},
        )
        self._record(new_data, step, self._log_reasons(step, reasons))

    def change(
        self,
        name:     str,
        reasons:  dict[str, pd.Series],
        new_data: pd.DataFrame,
        settings: dict[str, Any] | None = None,
    ) -> None:
        """
        Swap in new values for the same rows, and record it.

        Parameters
        ----------
        name : str
            The name of the step, e.g. 'causality'.

        reasons : dict[str, pd.Series]
            For each reason, True for the rows that change. A row can have
            several reasons.

        new_data : pd.DataFrame
            All the rows after the change, with the same index.

        settings : dict[str, Any] | None
            The settings of the cleaner behind this step.
        """
        changed = self._find_rows(reasons)
        self._validate_same_rows(new_data.index, "new_data")
        step = ChangeStep(
            name=name,
            **self._count(self.data, new_data),
            n_rows_changed=int(changed.sum()),
            reasons=self._count_reasons(reasons),
            settings=settings or {},
        )
        self._record(new_data, step, self._log_reasons(step, reasons))

    def merge(
        self,
        name:     str,
        new_data: pd.DataFrame,
        merged:   pd.DataFrame,
        settings: dict[str, Any] | None = None,
        incomplete_by_column: dict[str, int] | None = None,
    ) -> None:
        """
        Swap in the combined rows, and record which row went into which.

        Parameters
        ----------
        name : str
            The name of the step, e.g. 'close_in_time'.

        new_data : pd.DataFrame
            The rows after merging. A combined row keeps the index of the
            first row that went into it.

        merged : pd.DataFrame
            One row for each row that is gone, with its index and two
            columns: 'merged_into', the index of the row it went into, and
            'reason'.

        settings : dict[str, Any] | None
            The settings of the cleaner behind this step.

        incomplete_by_column : dict[str, int] | None
            The combined rows where a value was missing, for each column.
        """
        self._validate_merged(new_data, merged)
        step = MergeStep(
            name=name,
            **self._count(self.data, new_data),
            reasons=self._count_values(merged["reason"]),
            reasons_by_column=self._count_by_column(merged),
            incomplete_by_column=incomplete_by_column or {},
            settings=settings or {},
        )
        merged = merged.sort_index()
        lines  = self._build_log(
            step.name,
            step.ACTION,
            merged.index,
            merged["reason"].to_numpy(),
            merged["merged_into"].to_numpy(),
        )
        self._record(new_data, step, lines)

    def drop_columns(
        self,
        name:     str,
        columns:  list,
        settings: dict[str, Any] | None = None,
    ) -> None:
        """
        Take columns out, and record it. Every row stays.

        Parameters
        ----------
        name : str
            The name of the step, e.g. 'columns_not_in_semantics'.

        columns : list
            The columns to take out. It can be empty.

        settings : dict[str, Any] | None
            The settings of the cleaner behind this step.
        """
        new_data = self.data.drop(columns=columns)
        step     = DropColumnsStep(
            name=name,
            **self._count(self.data, new_data),
            columns_dropped=[str(col) for col in columns],
            settings=settings or {},
        )
        # no lines for the log: it is about rows
        self._record(new_data, step, self.log.iloc[:0])

    def _record(
        self, new_data: pd.DataFrame, step: CleaningStep, lines: pd.DataFrame
    ) -> None:
        """Update my data, steps, and log together. The only place I do."""
        self.data = new_data
        self.steps.append(step)
        self.log = pd.concat([self.log, lines], ignore_index=True)

    # ── Checks ────────────────────────────────────────────────────────────

    def _validate_same_rows(self, index: pd.Index, name: str) -> None:
        """Raise if index is not that of the rows left."""
        if not index.equals(self.data.index):
            raise ValueError(
                f"{_ERROR_PREFIX}: {name} must have the same rows as the "
                f"data, in the same order"
            )

    def _validate_merged(
        self, new_data: pd.DataFrame, merged: pd.DataFrame
    ) -> None:
        """Raise if any row is not accounted for after merging."""
        # each row is still there, or was merged. Never both, never neither
        after = new_data.index.append(merged.index)
        if not after.sort_values().equals(self.data.index.sort_values()):
            raise ValueError(
                f"{_ERROR_PREFIX}: each row must be either in new_data or "
                f"in merged, and only once"
            )
        # rows went into rows that are still there
        if not merged["merged_into"].isin(new_data.index).all():
            raise ValueError(
                f"{_ERROR_PREFIX}: 'merged_into' must be the index of a "
                f"row in new_data"
            )

    # ── Counting ──────────────────────────────────────────────────────────

    def _find_rows(self, reasons: dict[str, pd.Series]) -> pd.Series:
        """True for the rows with at least one reason."""
        found = pd.Series(False, index=self.data.index)
        for reason, rows in reasons.items():
            self._validate_same_rows(rows.index, f"the reason '{reason}'")
            found = found | rows
        return found

    def _count(
        self, before: pd.DataFrame, after: pd.DataFrame
    ) -> dict[str, int]:
        """Count rows and entities, before and after a step."""
        entity_col = self.semantics.entity_id_col
        return {
            "n_rows_in":      len(before),
            "n_rows_out":     len(after),
            "n_entities_in":  before[entity_col].nunique(),
            "n_entities_out": after[entity_col].nunique(),
        }

    def _count_reasons(self, reasons: dict[str, pd.Series]) -> dict[str, int]:
        """Count the rows of each reason, leaving out those with none."""
        return {
            reason: int(rows.sum())
            for reason, rows in reasons.items()
            if rows.any()
        }

    def _count_values(self, values: pd.Series) -> dict[str, int]:
        """Count how many times each value is there."""
        return {str(k): int(n) for k, n in values.value_counts().items()}

    def _count_by_column(
        self, merged: pd.DataFrame
    ) -> dict[str, dict[str, dict[str, int]]]:
        """Count the reasons for each value of each also_defined_by column."""
        if merged.empty:
            return {}
        return {
            column: {
                str(value): self._count_values(reasons)
                for value, reasons in merged["reason"].groupby(
                    self.data.loc[merged.index, column]
                )
            }
            for column in self.semantics.also_defined_by or []
        }

    # ── Logging ───────────────────────────────────────────────────────────

    def _build_log(
        self, step: str, action: str, rows: pd.Index, reason, merged_into=None
    ) -> pd.DataFrame:
        """Build one line of the log for each of the rows."""
        log = pd.DataFrame(
            {
                "original_row": rows.to_numpy(),
                "step":         step,
                "action":       action,
                "reason":       reason,
                "merged_into":  merged_into,
            }
        )
        return log.astype(
            {
                "original_row": "int64",
                "step":         str,
                "action":       str,
                "reason":       str,
                # integers that can be missing: only merged rows have one
                "merged_into":  "Int64",
            }
        )

    def _log_reasons(
        self, step: CleaningStep, reasons: dict[str, pd.Series]
    ) -> pd.DataFrame:
        """Build one line for each reason of each row, in row order."""
        for_each_reason = [
            self._build_log(step.name, step.ACTION, rows.index[rows], reason)
            for reason, rows in reasons.items()
        ]
        return pd.concat(for_each_reason).sort_values(
            "original_row", kind="stable"
        )

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return (
            f"TrackedRows(\n"
            f"  rows left : {len(self.data):,}\n"
            f"  steps     : {len(self.steps)}\n"
            f"  log lines : {len(self.log):,}\n"
            f")"
        )
