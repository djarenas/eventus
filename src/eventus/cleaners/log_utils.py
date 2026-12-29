"""
log_utils.py
Function for reading the log of a cleaner. The log is in tracked_rows.py.
"""
from __future__ import annotations

import pandas as pd


def find_raw_rows(
    data: pd.DataFrame, log: pd.DataFrame, action: str
) -> pd.DataFrame:
    """
    Find the raw rows that the log says this action happened to, and why.

    For example, if row 4 was rejected for two reasons:

        original_row  person  ...  cleaning_step  cleaning_reason
        4             2       ...  missing_dates  null_start | null_end

    Parameters
    ----------
    data : pd.DataFrame
        The raw data.

    log : pd.DataFrame
        The log of the cleaner. original_row is a position in data: 0, 1...

    action : str
        'rejected' or 'changed'.

    Returns
    -------
    pd.DataFrame
        The rows as in data, once for each step that did this to them, in
        the order of the log. It has two more columns, cleaning_step and
        cleaning_reason, and its index is original_row. Empty if there are
        no such rows.
    """
    lines = log[log["action"] == action]

    # the reasons for each row and step
    reasons = {}
    for row, step, reason in zip(
        lines["original_row"], lines["step"], lines["reason"]
    ):
        reasons.setdefault((row, step), []).append(reason)

    rows        = [row for row, _ in reasons]
    found       = data.iloc[rows].copy()
    found.index = pd.Index(rows, name="original_row", dtype="int64")
    return found.assign(
        cleaning_step=[step for _, step in reasons],
        cleaning_reason=[" | ".join(r) for r in reasons.values()]
    )
