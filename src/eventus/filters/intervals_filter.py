"""
intervals_filter.py
IntervalsFilter — the parent of EpisodesFilter and AnalysisPeriodsFilter.
"""
from __future__ import annotations

from abc import ABC

from eventus.data_objects.intervals import Intervals
from eventus.filters.filter_base import Filter
import eventus.filters.filter_utils as filter_utils

_ERROR_PREFIX = "[IntervalsFilter] Error"


class IntervalsFilter(Filter, ABC):
    """
    I am the parent class of filters that must deal with start and end dates.

    I am never created directly. A child says which data it is for, adds its
    own types of filter, and has its own __repr__.

    The constructor of Filter checks for:
      1) a data object.
    This level's constructor checks for:
      1) the data object of my child, which has a start and an end.

    Parameters
    ----------
    data_object : Intervals
        The data to filter.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Filter
    data_object: Intervals  # the data to filter, never changed

    # Populated at this level: none

    # The class I work with. Each child has its own.
    DATA_OBJECT = Intervals  # what I filter, and what I return

    def __init__(self, data_object: Intervals) -> None:
        # Parent constructor: a data object
        try:
            super().__init__(data_object)
        except TypeError as e:
            # name this class too, and keep the original error
            raise TypeError(f"{_ERROR_PREFIX}: {e}") from e

        # it is the one for my child, so events fail this early
        filter_utils.validate_data_object(
            data_object, self.DATA_OBJECT, _ERROR_PREFIX
        )

    # ── The abstract method the parent asked for ──────────────────────────

    def get_date_columns(self) -> list[str]:
        """Return the start and the end columns."""
        semantics = self.data_object.semantics
        return [semantics.start_time_col, semantics.end_time_col]
