"""
filter_base.py
Filter — the parent of EventsFilter and IntervalsFilter.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from eventus.data_objects.dated_records_base import DatedRecords
import eventus.filters.filter_utils as filter_utils

_ERROR_PREFIX = "[Filter] Error"


class Filter(ABC):
    """
    I am what every filter has in common:
      1) the data object to filter,
      2) keeping only some entities,
      3) keeping only some dates.

    Each type of filter is a method, and returns a new data object with the
    rows that were kept. The one that I was given never changes.

    I am never created directly. A child says which data it is for and which
    are its dates, adds its own types of filter, and has its own __repr__.

    My constructor checks for:
      1) a data object. Each child checks that it is its own.

    Parameters
    ----------
    data_object : DatedRecords
        The data to filter.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    data_object: DatedRecords  # the data to filter, never changed

    # The class I work with. Each child has its own.
    DATA_OBJECT = DatedRecords  # what I filter, and what I return

    def __init__(self, data_object: DatedRecords) -> None:
        # the input is a data object. The error names the one of my child.
        if not isinstance(data_object, DatedRecords):
            raise TypeError(
                f"{_ERROR_PREFIX}: the data to filter must be of type "
                f"{self.DATA_OBJECT.__name__}, "
                f"got {type(data_object).__name__}"
            )
        self.data_object = data_object

    # ── Abstract methods: those each child must provide ───────────────────

    @abstractmethod
    def get_date_columns(self) -> list[str]:
        """
        Return the date columns, in order.

        Must be written by the child class since each kind of data has its
        own: events have one date, and intervals have a start and an end.

        For example, ['visit_date'], or ['admitted', 'discharged'].
        """
        raise NotImplementedError(
            f"{_ERROR_PREFIX}: get_date_columns() must be written by the "
            f"child class"
        )

    @abstractmethod
    def __repr__(self) -> str:
        """Each child prints itself."""
        raise NotImplementedError(
            f"{_ERROR_PREFIX}: __repr__() must be written by the child class"
        )

    # ── Types of filter ───────────────────────────────────────────────────

    def keep_entities(self, entity_ids) -> DatedRecords:
        """
        Keep only the rows of these entities.

        Parameters
        ----------
        entity_ids : list | set | pd.Series | np.ndarray
            The IDs to keep.

        Returns
        -------
        DatedRecords
            A new data object, with the rows that were kept.
        """
        data = self.data_object.data
        kept = data[self.data_object.semantics.entity_id_col].isin(entity_ids)
        return self._build_data_object(data[kept])

    def keep_dates(
        self,
        start: str | pd.Timestamp | None = None,
        end:   str | pd.Timestamp | None = None
    ) -> DatedRecords:
        """
        Keep only the rows between two dates, the same for every entity.

        The two dates themselves are kept. Intervals must be completely
        inside: they do not start before the start, or end after the end.

        Parameters
        ----------
        start, end : str | pd.Timestamp | None
            The first and the last date to keep. None means no limit on
            that side, but at least one must be given.

        Returns
        -------
        DatedRecords
            A new data object, with the rows that were kept.
        """
        start, end = filter_utils.read_limits(
            start, end, f"[{type(self).__name__}] Error in keep_dates()"
        )
        data = self.data_object.data

        # events have only one date, so it is both the first and the last
        date_cols = self.get_date_columns()
        kept      = pd.Series(True, index=data.index)
        if start is not None:
            kept &= data[date_cols[0]] >= start
        if end is not None:
            kept &= data[date_cols[-1]] <= end
        return self._build_data_object(data[kept])

    # ── Printing ──────────────────────────────────────────────────────────

    def _format_repr(self) -> str:
        """Lay out what I filter, for a child's __repr__."""
        return (
            f"{type(self).__name__}(\n"
            f"  data : {type(self.data_object).__name__}\n"
            f"  rows : {len(self.data_object):,}\n"
            f")"
        )

    # ── Helpers ───────────────────────────────────────────────────────────

    def _build_data_object(self, kept: pd.DataFrame) -> DatedRecords:
        """Build the new data object, with its own copy of the rows kept."""
        return self.DATA_OBJECT._construct_from_cleaned(
            kept, self.data_object.semantics
        )
