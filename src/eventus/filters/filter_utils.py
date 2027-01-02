"""
filter_utils.py
Functions that the filters share.
"""
from __future__ import annotations

import pandas as pd

from eventus.data_objects.analysis_periods import AnalysisPeriods
from eventus.data_objects.dated_records_base import DatedRecords


def validate_data_object(
    data_object, expected: type[DatedRecords], error_prefix: str
) -> None:
    """Raise if data_object is not the expected kind."""
    if not isinstance(data_object, expected):
        raise TypeError(
            f"{error_prefix}: the data to filter must be of type "
            f"{expected.__name__}, got {type(data_object).__name__}"
        )


def read_limits(
    start:        str | pd.Timestamp | None,
    end:          str | pd.Timestamp | None,
    error_prefix: str
) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """
    Read the first and the last date to keep.

    Raises an error if both are None, if one is not a date, or if the start
    is after the end.

    Parameters
    ----------
    start, end : str | pd.Timestamp | None
        The two dates. None means no limit on that side.

    error_prefix : str
        Who is asking, for the error.

    Returns
    -------
    tuple[pd.Timestamp | None, pd.Timestamp | None]
        The same two, as dates.
    """
    if start is None and end is None:
        raise ValueError(
            f"{error_prefix}: at least one of start or end must be given"
        )
    limits = {"start": start, "end": end}
    for name, value in limits.items():
        if value is None:
            continue
        try:
            limits[name] = pd.Timestamp(value)
        except (TypeError, ValueError) as e:
            raise ValueError(
                f"{error_prefix}: {name}={value!r} could not be read as a "
                f"date"
            ) from e

    start, end = limits["start"], limits["end"]
    if start is not None and end is not None and start > end:
        raise ValueError(
            f"{error_prefix}: start ({start.date()}) must not be after end "
            f"({end.date()})"
        )
    return start, end


def find_periods(
    data_object:  DatedRecords,
    periods:      AnalysisPeriods,
    error_prefix: str
) -> pd.DataFrame:
    """
    Find the analysis period of each row, which is the one of its entity.

    For example, if patient P1 has all of 2022, and P2 has no period:

        row  patient  visit        period_start  period_end
        0    P1       2022-03-01   2022-01-01    2022-12-31
        1    P2       2022-05-01   NaT           NaT

    A date is never before or after NaT, so the rows with no period are
    not inside one.

    Parameters
    ----------
    data_object : DatedRecords
        The data to filter.

    periods : AnalysisPeriods
        One period per entity. Its entity column must have the same name as
        the one of data_object.

    error_prefix : str
        Who is asking, for the error.

    Returns
    -------
    pd.DataFrame
        period_start and period_end, with the same index as the data.
    """
    if not isinstance(periods, AnalysisPeriods):
        raise TypeError(
            f"{error_prefix}: periods must be of type AnalysisPeriods, "
            f"got {type(periods).__name__}"
        )
    entity_col = data_object.semantics.entity_id_col
    if periods.semantics.entity_id_col != entity_col:
        raise ValueError(
            f"{error_prefix}: the entity column must have the same name in "
            f"both. It is {entity_col!r} in the data to filter, and "
            f"{periods.semantics.entity_id_col!r} in the periods"
        )
    limits = periods.data[
        [
            entity_col,
            periods.semantics.start_time_col,
            periods.semantics.end_time_col
        ]
    ].set_axis([entity_col, "period_start", "period_end"], axis=1)

    # how='left' keeps every row, in the same order
    found = data_object.data[[entity_col]].merge(
        limits, on=entity_col, how="left"
    )
    found.index = data_object.data.index
    return found[["period_start", "period_end"]]
