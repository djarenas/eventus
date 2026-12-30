"""
periods_utils.py
Functions for entities that have more than one analysis period.

find_periods_to_reject() is for keeping one of them, or none.
find_first_to_last() is for making them one.
"""
from __future__ import annotations

import pandas as pd

from eventus.semantics.analysis_period_semantics import AnalysisPeriodSemantics


def find_periods_to_reject(
    data:            pd.DataFrame,
    semantics:       AnalysisPeriodSemantics,
    several_periods: str
) -> dict[str, pd.Series]:
    """
    Find the periods to reject, so that no entity has more than one.

    For example, if patient P1 has two periods and 'longest' is kept:

        row  patient  start  end     not_the_longest_period
        0    P1       Jan 1  Mar 31  True
        1    P1       Jun 1  Dec 31  False
        2    P2       Jan 1  Dec 31  False

    Parameters
    ----------
    data : pd.DataFrame
        Clean rows.

    semantics : AnalysisPeriodSemantics
        What the columns of data mean.

    several_periods : str
        'reject', 'first', 'last', or 'longest', as in the cleaner config.

    Returns
    -------
    dict[str, pd.Series]
        The reason, and True for each row to reject.
    """
    entity = data[semantics.entity_id_col]
    if several_periods == "reject":
        return {"more_than_one_period": entity.duplicated(keep=False)}

    # rows with the same start stay in the order they were
    start  = data[semantics.start_time_col].sort_values(kind="stable")
    length = data[semantics.end_time_col].loc[start.index] - start

    # the one to keep goes first
    best_first = {
        "first":   start.index,
        "last":    start.index[::-1],
        "longest": length.sort_values(ascending=False, kind="stable").index
    }[several_periods]
    kept = entity.loc[best_first].drop_duplicates().index
    return {
        f"not_the_{several_periods}_period": pd.Series(
            ~data.index.isin(kept), index=data.index
        )
    }


def find_first_to_last(
    data: pd.DataFrame, semantics: AnalysisPeriodSemantics
) -> pd.DataFrame:
    """
    Find the periods that go into the first one of the same entity, no
    matter how far apart they are.

    Returns the same table as merge_utils.find_close_in_time(). However,
    the only reason possible is 'first_start_to_last_end'.

    Parameters
    ----------
    data : pd.DataFrame
        Clean rows, from merge_utils.sort_by_start().

    semantics : AnalysisPeriodSemantics
        What the columns of data mean.
    """
    row   = data.index.to_series()
    first = row.groupby(data[semantics.entity_id_col]).transform("first")
    return pd.DataFrame(
        {"merged_into": first, "reason": "first_start_to_last_end"}
    )[first != row]
