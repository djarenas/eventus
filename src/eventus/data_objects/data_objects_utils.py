"""
data_objects_utils.py
Checks for the data objects. Each one raises an error that starts with
the error_prefix of the class that called it.
"""
from __future__ import annotations

import pandas as pd

from eventus.semantics.semantics_base import Semantics


def validate_dataframe(data, error_prefix: str) -> None:
    """Raise if data is not a DataFrame."""
    if not isinstance(data, pd.DataFrame):
        raise TypeError(
            f"{error_prefix}: data must be a pandas DataFrame, "
            f"got {type(data).__name__}"
        )


def validate_semantics_type(
    semantics, expected: type[Semantics], error_prefix: str
) -> None:
    """Raise if semantics is not the expected kind."""
    if not isinstance(semantics, expected):
        raise TypeError(
            f"{error_prefix}: semantics must be of type "
            f"{expected.__name__}, got {type(semantics).__name__}"
        )


def validate_columns_exist(
    data: pd.DataFrame, columns: list[str], error_prefix: str
) -> None:
    """Raise if any of the columns is not in the data."""
    missing = [col for col in columns if col not in data.columns]
    if missing:
        raise ValueError(
            f"{error_prefix}: missing required columns: {missing}. "
            f"Available: {sorted(data.columns.tolist(), key=str)}"
        )


def validate_no_missing(
    data:          pd.DataFrame,
    columns:       list[str],
    entity_id_col: str,
    cleaner:       str,
    error_prefix:  str,
) -> None:
    """
    Raise if any of the columns has a missing value.

    Dates must be read first: one that could not be read is missing.
    """
    counts = {col: int(data[col].isna().sum()) for col in columns}
    bad    = {col: n for col, n in counts.items() if n > 0}
    if bad:
        details  = ", ".join(
            f"'{col}' contains {n:,}" for col, n in bad.items()
        )
        rows     = data[list(bad)].isna().any(axis=1)
        examples = data.loc[rows, entity_id_col].dropna().head(3).tolist()
        example  = f"Example entity IDs: {examples}. " if examples else ""
        raise ValueError(
            f"{error_prefix}: {details} null or unparseable value(s). "
            f"{example}"
            f"Use {cleaner} to handle these first."
        )


def validate_start_before_end(
    data:          pd.DataFrame,
    start_col:     str,
    end_col:       str,
    entity_id_col: str,
    cleaner:       str,
    error_prefix:  str,
) -> None:
    """Raise if any row starts after it ends."""
    bad = data[data[start_col] > data[end_col]]
    if not bad.empty:
        examples = bad[[entity_id_col, start_col, end_col]].head(3)
        raise ValueError(
            f"{error_prefix}: {len(bad):,} row(s) violate causality — "
            f"start must be before or equal to end. "
            f"Examples: {examples.to_dict('records')}. "
            f"Use {cleaner} to swap or remove these rows first."
        )


def validate_one_row_per_entity(
    data: pd.DataFrame, entity_id_col: str, error_prefix: str
) -> None:
    """Raise if any entity has more than one row."""
    repeated = data[entity_id_col].duplicated()
    if repeated.any():
        dupes = data.loc[repeated, entity_id_col].unique().tolist()
        raise ValueError(
            f"{error_prefix}: entity_id_col '{entity_id_col}' must be unique "
            f"across all rows. Duplicate entities found: {dupes[:5]}"
            f"{'...' if len(dupes) > 5 else ''}"
        )
