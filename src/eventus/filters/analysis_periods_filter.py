"""
analysis_periods_filter.py
AnalysisPeriodsFilter — keep a part of an AnalysisPeriods object.
"""
from __future__ import annotations

import pandas as pd

from eventus.data_objects.analysis_periods import AnalysisPeriods
from eventus.filters.intervals_filter import IntervalsFilter

_ERROR_PREFIX = "[AnalysisPeriodsFilter] Error"


class AnalysisPeriodsFilter(IntervalsFilter):
    """
    I keep a part of an AnalysisPeriods object: some entities, or some
    dates.

    Each entity in an AnalysisPeriods object has one period; therefore I
    keep or leave out entities, and never cut a period.

    Each type of filter is a method, and returns a new AnalysisPeriods. The
    one that I was given never changes. If no period is kept, I raise an
    error: there are no AnalysisPeriods without at least one entity.

    The constructor of Filter checks for:
      1) a data object.
    The constructor of IntervalsFilter checks for:
      1) an AnalysisPeriods object.
    This level's constructor checks for nothing else.

    Parameters
    ----------
    data_object : AnalysisPeriods
        The analysis periods to filter.

    Examples
    --------
    >>> from eventus import AnalysisPeriods, AnalysisPeriodsFilter
    >>> year_2022 = AnalysisPeriods.construct_from_calendar(
    ...     entity_ids=[1, 2, 3],
    ...     start="2022-01-01",
    ...     end="2022-12-31",
    ...     entity_col="patient_id",
    ... )
    >>> len(AnalysisPeriodsFilter(year_2022).keep_entities([1, 2]))
    2
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Filter and IntervalsFilter
    data_object: AnalysisPeriods  # the periods to filter, never changed

    # Populated at this level: none

    # The class I work with
    DATA_OBJECT = AnalysisPeriods  # what I filter, and what I return

    def __init__(self, data_object: AnalysisPeriods) -> None:
        # Parent constructor: the type of the data object
        try:
            super().__init__(data_object)
        except TypeError as e:
            # name this class too, and keep the original error
            raise TypeError(f"{_ERROR_PREFIX}: {e}") from e

    # ── The other abstract method the parent asked for ────────────────────

    def __repr__(self) -> str:
        return self._format_repr()

    # ── Helpers ───────────────────────────────────────────────────────────

    def _build_data_object(self, kept: pd.DataFrame) -> AnalysisPeriods:
        """
        Build the new object, with its own copy of the rows kept.

        As in my parent, but it also keeps the description, says that it was
        filtered, and checks that there is at least one entity.
        """
        periods = AnalysisPeriods(
            kept,
            self.data_object.semantics,
            description=self.data_object.description
        )
        periods.how_built = f"{self.data_object.how_built} (filtered)"
        return periods
