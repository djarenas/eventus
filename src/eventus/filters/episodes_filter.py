"""
episodes_filter.py
EpisodesFilter — keep a part of an Episodes object.
"""
from __future__ import annotations

from eventus.data_objects.analysis_periods import AnalysisPeriods
from eventus.data_objects.episodes import Episodes
from eventus.filters.intervals_filter import IntervalsFilter
import eventus.filters.filter_utils as filter_utils

_ERROR_PREFIX = "[EpisodesFilter] Error"


class EpisodesFilter(IntervalsFilter):
    """
    I am the filter for Episodes objects. I can keep entries based on
    entities, dates, or what is inside the analysis period of each entity.

    Each type of filter is a method, and returns a new Episodes. The
    Episodes object I was given never changes.

    The constructor of Filter checks for:
      1) a data object.
    The constructor of IntervalsFilter checks for:
      1) an Episodes object.
    This level's constructor checks for nothing else.

    Parameters
    ----------
    data_object : Episodes
        The episodes to filter.

    Examples
    --------
    >>> import pandas as pd
    >>> from eventus import AnalysisPeriods, Episodes, EpisodeSemantics
    >>> from eventus import EpisodesFilter
    >>> stays = Episodes(
    ...     pd.DataFrame(
    ...         {
    ...             "patient_id": [1, 2],
    ...             "admitted":   pd.to_datetime(["2021-12-30", "2022-03-01"]),
    ...             "discharged": pd.to_datetime(["2022-01-05", "2022-03-04"]),
    ...         }
    ...     ),
    ...     EpisodeSemantics(
    ...         entity_id_col="patient_id",
    ...         start_time_col="admitted",
    ...         end_time_col="discharged",
    ...     ),
    ... )
    >>> year_2022 = AnalysisPeriods.construct_from_calendar(
    ...     entity_ids=[1, 2],
    ...     start="2022-01-01",
    ...     end="2022-12-31",
    ...     entity_col="patient_id",
    ... )
    >>> inside = EpisodesFilter(stays).keep_inside_periods(year_2022)
    >>> inside.data["admitted"].astype(str).tolist()
    ['2022-01-01', '2022-03-01']
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from Filter and IntervalsFilter
    data_object: Episodes  # the episodes to filter, never changed

    # Populated at this level: none

    # The class I work with
    DATA_OBJECT = Episodes  # what I filter, and what I return

    def __init__(self, data_object: Episodes) -> None:
        # Parent constructor: the type of the data object
        try:
            super().__init__(data_object)
        except TypeError as e:
            # name this class too, and keep the original error
            raise TypeError(f"{_ERROR_PREFIX}: {e}") from e

    # ── The other abstract method the parent asked for ────────────────────

    def __repr__(self) -> str:
        return self._format_repr()

    # ── Types of filter ───────────────────────────────────────────────────

    def keep_inside_periods(
        self, periods: AnalysisPeriods, clip: bool = True
    ) -> Episodes:
        """
        Keep only what is inside the analysis period of each entity.

        The first and the last day of the period are kept. If an entity has
        no period, none of its episodes are kept.

        For example, a stay from December 30 to January 5, when the period
        starts on January 1:
            clip=True: it is cut, and is now from January 1 to January 5.
            clip=False: it is not kept.

        Parameters
        ----------
        periods : AnalysisPeriods
            One period per entity. Its entity column must have the same
            name as the one of the episodes.

        clip : bool
            What to do with an episode that is only partly inside. True
            (default): cut it at the edge. False: do not keep it.

        Returns
        -------
        Episodes
            A new object, with the episodes that were kept.
        """
        found = filter_utils.find_periods(
            self.data_object,
            periods,
            f"{_ERROR_PREFIX} in keep_inside_periods()"
        )
        data = self.data_object.data
        start_col, end_col = self.get_date_columns()
        first, last = found["period_start"], found["period_end"]

        if not clip:
            kept = (data[start_col] >= first) & (data[end_col] <= last)
            return self._build_data_object(data[kept])

        # some part of it is inside, so cut what is not
        kept = (data[end_col] >= first) & (data[start_col] <= last)
        data = data[kept].copy()
        data[start_col] = data[start_col].clip(lower=first[kept])
        data[end_col]   = data[end_col].clip(upper=last[kept])
        return self._build_data_object(data)
