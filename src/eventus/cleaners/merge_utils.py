"""
merge_utils.py
Functions for merging rows, in two parts:

1) find which rows go together, and why. For intervals,
   find_close_in_time(). For events, find_same_date().
2) combine_rows() builds the merged rows. It is the same for both.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from eventus.semantics.event_semantics import EventSemantics
from eventus.semantics.interval_semantics import IntervalSemantics
from eventus.semantics.semantics_base import Semantics


# ── 1. Find which rows go together ────────────────────────────────────────


def sort_by_start(
    data: pd.DataFrame, semantics: IntervalSemantics
) -> pd.DataFrame:
    """Put the rows that could be merged next to each other, by start."""
    order = pd.DataFrame(
        {
            "group": _number_groups(data, semantics, []),
            "start": data[semantics.start_time_col]
        }
    )
    # rows with the same start stay in the order they were
    return data.loc[order.sort_values(["group", "start"]).index]


def find_close_in_time(
    data: pd.DataFrame, semantics: IntervalSemantics, meaningful_gap_days: int
) -> pd.DataFrame:
    """
    Find the rows that overlap an earlier one, or almost touch it.

    Two rows can only be merged if they have the same entity and the same
    also_defined_by values. A blank value matches nothing.

    The new dataframe has the columns merged_into and reason. For example,
    if rows 1 and 2 both go into row 0:

           merged_into       reason
        1            0  overlapping
        2            0     adjacent

    Parameters
    ----------
    data : pd.DataFrame
        Clean rows, from sort_by_start().

    semantics : IntervalSemantics
        What the columns of data mean.

    meaningful_gap_days : int
        The longest gap that still counts as close, in days.

    Returns
    -------
    pd.DataFrame
        One row for each row that goes into another, with its index:

        - merged_into: the index of the first row it goes together with.
        - reason: 'overlapping' if it starts before the others end,
          'same_day' if it starts on the day they end, and 'adjacent' if
          it starts after that.
    """
    group = _number_groups(data, semantics, [])
    start = data[semantics.start_time_col]
    end   = data[semantics.end_time_col]

    # the latest end of the rows before this one. The first has none
    end_so_far = end.groupby(group).cummax().groupby(group).shift()
    # a blank is never close, so the first row of a group is on its own
    is_close   = start - end_so_far <= pd.Timedelta(days=meaningful_gap_days)

    # each close row goes into the last one that was not
    row         = data.index.to_series()
    merged_into = row.mask(is_close).ffill().astype(row.dtype)
    reason      = np.select(
        [
            start < end_so_far,
            start.dt.normalize() == end_so_far.dt.normalize()
        ],
        ["overlapping", "same_day"],
        default="adjacent"
    )
    return pd.DataFrame(
        {"merged_into": merged_into, "reason": reason}, index=data.index
    )[is_close]


def find_same_date(
    data: pd.DataFrame, semantics: EventSemantics
) -> pd.DataFrame:
    """
    Find the events on the same date as an earlier one.

    Two events can only be merged if they have the same entity and the
    same also_defined_by values. A blank value matches nothing.

    Returns the same table as find_close_in_time(). However, the only
    reason possible is 'same_date'.
    """
    group = _number_groups(data, semantics, [semantics.date_col])
    row   = data.index.to_series()
    first = row.groupby(group).transform("first")
    return pd.DataFrame({"merged_into": first, "reason": "same_date"})[
        first != row
    ]


def _number_groups(
    data: pd.DataFrame, semantics: Semantics, more_cols: list[str]
) -> pd.Series:
    """
    Number the groups of rows that could be merged: same entity, same
    also_defined_by, and same more_cols.

    Example of what the pd.Series looks like (the last column), if
    also_defined_by is the hospital:

        row  patient  hospital  group
        0    P1       A         0
        1    P1       A         0
        2    P1       B         1
        3    P1       (blank)   2
        4    P1       (blank)   3
        5    P2       A         4
    """
    defined_by = semantics.also_defined_by or []
    # a blank matches nothing, so each of those rows is its own group
    has_blank  = data[defined_by].isna().any(axis=1)
    row_key    = np.where(has_blank, np.arange(len(data)), -1)
    return data.groupby(
        [semantics.entity_id_col, *more_cols, *defined_by, row_key],
        sort=False,
        dropna=False
    ).ngroup()


# ── 2. Combine them ───────────────────────────────────────────────────────


def combine_rows(
    data:               pd.DataFrame,
    merged:             pd.DataFrame,
    semantics:          Semantics,
    rules:              dict[str, str],
    keep_original_rows: bool = False
) -> pd.DataFrame:
    """
    Combine the rows that go together into one.

    A combined row keeps the index and the start of the first row, and has
    the latest end. Only the columns that the semantics names are kept.

    Parameters
    ----------
    data : pd.DataFrame
        Clean rows. Descriptors are combined in this order.

    merged : pd.DataFrame
        From find_close_in_time() or find_same_date().

    semantics : Semantics
        What the columns of data mean.

    rules : dict[str, str]
        How to combine each descriptor column, e.g. {'bmi': 'median'}. A
        column with no rule is a 'sequence'.

    keep_original_rows : bool
        Add the column original_rows, with the index of each row that went
        into this one, e.g. '0 | 1 | 2'.
    """
    # the row that each row ends up in. If not merged, itself
    into = data.index.to_series()
    into.update(merged["merged_into"])

    date_cols = (
        [semantics.start_time_col, semantics.end_time_col]
        if isinstance(semantics, IntervalSemantics)
        else [semantics.date_col]
    )
    combined = data.loc[
        ~data.index.isin(merged.index),
        [
            semantics.entity_id_col,
            *date_cols,
            *(semantics.also_defined_by or [])
        ]
    ].copy()

    if isinstance(semantics, IntervalSemantics):
        end_col           = semantics.end_time_col
        combined[end_col] = data[end_col].groupby(into).max()

    for col, descriptor in (semantics.descriptor_cols or {}).items():
        rule      = rules.get(col, "sequence")
        aggregate = (
            _aggregate_numeric
            if descriptor.type == "numeric" and col in rules
            else _aggregate_category
        )
        combined[col] = [
            aggregate(values, rule)
            for values in _collect(data[col], into, combined.index)
        ]

    if keep_original_rows:
        combined["original_rows"] = [
            " | ".join(rows)
            for rows in _collect(
                data.index.to_series(), into, combined.index
            )
        ]
    return combined


def _collect(
    column: pd.Series, into: pd.Series, order: pd.Index
) -> list[list[str]]:
    """List the values, as text, that go into each row of order."""
    values = {row: [] for row in order}
    for row, value in zip(into, column):
        values[row].append(str(value))
    return list(values.values())


def _aggregate_category(values: list[str], rule: str) -> str:
    """
    Aggregate a list of category values into a pipe-delimited string.

    "sequence" — all values in order, including duplicates.
    "unique"   — unique values only, alphabetical order.
    """
    clean = [v for v in values if v not in ("nan", "None", "")]
    if not clean:
        return ""
    if rule == "unique":
        return " | ".join(sorted(set(clean)))
    return " | ".join(clean)


def _aggregate_numeric(values: list[str], rule: str) -> float | None:
    """Aggregate a list of numeric string values into a scalar."""
    nums = []
    for v in values:
        try:
            nums.append(float(v))
        except (ValueError, TypeError):
            pass
    if not nums:
        return None
    arr = np.array(nums)
    if rule == "mean":     return float(np.mean(arr))
    if rule == "median":   return float(np.median(arr))
    if rule == "min":      return float(np.min(arr))
    if rule == "max":      return float(np.max(arr))
    if rule == "variance": return float(np.var(arr))
    return None
