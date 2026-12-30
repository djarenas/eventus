"""
merge_utils.py
Functions for merging rows, in three parts:

1) find which rows go together, and why. For intervals,
   find_close_in_time(). For events, find_same_date().
2) combine_rows() builds the merged rows. It is the same for both.
3) count_incomplete() says where a missing value was left out.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import eventus.contracts as contracts
import eventus.missing_utils as missing_utils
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
    the latest end. Its ID and type have every different value, e.g.
    'S1 | S2'. Only the columns that the semantics names are kept.

    In joined text, a missing value is written as MISSING, e.g.
    'flu | MISSING'. A number is combined from the values that are there,
    and count_incomplete() says how often one was missing. If they are all
    missing, the result is blank.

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
        into this one, e.g. '0 | 1 | 2'. If data already has it, from an
        earlier step, those rows are joined.
    """
    into = _find_destinations(data, merged)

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

    for col in find_label_cols(semantics):
        # each value once, in order
        combined[col] = [
            _aggregate_category(list(dict.fromkeys(values)), "sequence")
            for values in _collect(data[col], into, combined.index)
        ]

    if keep_original_rows:
        rows_so_far = (
            data["original_rows"]
            if "original_rows" in data
            else data.index.to_series()
        )
        combined["original_rows"] = [
            " | ".join(rows)
            for rows in _collect(rows_so_far, into, combined.index)
        ]
    return combined


def _find_destinations(
    data: pd.DataFrame, merged: pd.DataFrame
) -> pd.Series:
    """Find the row that each row ends up in. If not merged, itself."""
    into = data.index.to_series()
    into.update(merged["merged_into"])
    return into


def find_label_cols(semantics: Semantics) -> list[str]:
    """Find the ID and type columns that the semantics names, if any."""
    names = ("event_id_col", "episode_id_col", "episode_type_col")
    cols  = [getattr(semantics, name, None) for name in names]
    return [col for col in cols if col is not None]


def _collect(
    column: pd.Series, into: pd.Series, order: pd.Index
) -> list[list[str | None]]:
    """
    List the values, as text, that go into each row of order. None if
    missing.
    """
    values  = {row: [] for row in order}
    missing = missing_utils.find_missing(column)
    for row, value, is_missing in zip(into, column, missing):
        values[row].append(None if is_missing else str(value))
    return list(values.values())


def _aggregate_category(
    values: list[str | None], rule: str
) -> str | float:
    """
    Aggregate a list of category values into a pipe-delimited string.

    "sequence" — all values in order, including duplicates.
    "unique"   — unique values only, alphabetical order, MISSING last.

    If they are all missing, the result is missing too.
    """
    known = [v for v in values if v is not None]
    if not known:
        return contracts.MISSING_VALUES["text"]
    word = contracts.MISSING_IN_JOINED_TEXT
    if rule == "unique":
        some_missing = len(known) < len(values)
        return " | ".join(
            sorted(set(known)) + ([word] if some_missing else [])
        )
    return " | ".join(word if v is None else v for v in values)


def _aggregate_numeric(
    values: list[str | None], rule: str
) -> float | None:
    """Aggregate a list of numeric string values into a scalar."""
    # a missing value does not wipe out the others
    known = [float(v) for v in values if v is not None]
    if not known:
        return contracts.MISSING_VALUES["number"]
    arr = np.array(known)
    if rule == "mean":   return float(np.mean(arr))
    if rule == "median": return float(np.median(arr))
    if rule == "min":    return float(np.min(arr))
    if rule == "max":    return float(np.max(arr))
    return None


# ── 3. Say where a missing value was left out ─────────────────────────────


def count_incomplete(
    data: pd.DataFrame, merged: pd.DataFrame, semantics: Semantics
) -> dict[str, int]:
    """
    Count the combined rows where some values were missing, but not all.

    For example, a stay with a BMI of 25 that comes from 20, missing, and
    30. Its BMI looks like any other, so the report has to say it.

    Parameters
    ----------
    data, merged, semantics
        The same as in combine_rows().

    Returns
    -------
    dict[str, int]
        For each descriptor, ID, or type column, the number of combined
        rows, e.g. {'bmi': 1}. Columns with none are left out.
    """
    into   = _find_destinations(data, merged)
    counts = {}
    cols   = [*(semantics.descriptor_cols or {}), *find_label_cols(semantics)]
    for col in cols:
        groups = missing_utils.find_missing(data[col]).groupby(into)
        # a row that was not combined cannot have some, but not all
        n_rows = int((groups.any() & ~groups.all()).sum())
        if n_rows:
            counts[col] = n_rows
    return counts
