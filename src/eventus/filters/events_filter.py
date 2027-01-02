"""
events_filter.py
EventsFilter — keep a part of an Events object.
"""
from __future__ import annotations

from eventus.data_objects.analysis_periods import AnalysisPeriods
from eventus.data_objects.events import Events
from eventus.filters.filter_base import Filter
import eventus.filters.filter_utils as filter_utils

_ERROR_PREFIX = "[EventsFilter] Error"


class EventsFilter(Filter):
    """
    As the filter for Events objects, I can specify which entities, and dates
    to keep. I can also keep events within the analysis periods of each entity.

    Each type of filter is a method, and returns a new Events. The Events
    object that I was given never changes.

    The constructor of Filter checks for:
      1) a data object.
    This level's constructor checks for:
      1) an Events object.

    Parameters
    ----------
    data_object : Events
        The events to filter.

    Examples
    --------
    >>> import pandas as pd
    >>> from eventus import Events, EventSemantics, EventsFilter
    >>> visits = Events(
    ...     pd.DataFrame(
    ...         {
    ...             "patient_id": [1, 1, 2],
    ...             "visit_date": pd.to_datetime(
    ...                 ["2021-12-30", "2022-03-01", "2022-05-01"]
    ...             ),
    ...         }
    ...     ),
    ...     EventSemantics(entity_id_col="patient_id", date_col="visit_date"),
    ... )
    >>> visits_2022 = EventsFilter(visits).keep_dates(start="2022-01-01")
    >>> len(visits), len(visits_2022)
    (3, 2)
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Filter
    data_object: Events  # the events to filter, never changed

    # Populated at this level: none

    # The class I work with
    DATA_OBJECT = Events  # what I filter, and what I return

    def __init__(self, data_object: Events) -> None:
        # Parent constructor: a data object
        try:
            super().__init__(data_object)
        except TypeError as e:
            # name this class too, and keep the original error
            raise TypeError(f"{_ERROR_PREFIX}: {e}") from e

        # it is the one I work with
        filter_utils.validate_data_object(
            data_object, self.DATA_OBJECT, _ERROR_PREFIX
        )

    # ── The abstract methods the parent asked for ─────────────────────────

    def get_date_columns(self) -> list[str]:
        """Return the date column. Events have only one."""
        return [self.data_object.semantics.date_col]

    def __repr__(self) -> str:
        return self._format_repr()

    # ── Types of filter ───────────────────────────────────────────────────

    def keep_inside_periods(self, periods: AnalysisPeriods) -> Events:
        """
        Keep only the events inside the analysis period of their entity.

        The first and the last day of the period are kept. If an entity has
        no period, none of its events are kept.

        Parameters
        ----------
        periods : AnalysisPeriods
            One period per entity. Its entity column must have the same
            name as the one of the events.

        Returns
        -------
        Events
            A new object, with the events that were kept.
        """
        found = filter_utils.find_periods(
            self.data_object,
            periods,
            f"{_ERROR_PREFIX} in keep_inside_periods()"
        )
        data = self.data_object.data
        date = data[self.data_object.semantics.date_col]
        kept = (date >= found["period_start"]) & (date <= found["period_end"])
        return self._build_data_object(data[kept])
