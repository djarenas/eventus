"""
analysis_period_filter.py
AnalysisPeriodFilter — filter a validated AnalysisPeriods object
by entities or date range.

Filters are chainable — each method returns a new AnalysisPeriodFilter
wrapping the filtered AnalysisPeriods, so calls can be composed
in sequence.

The original AnalysisPeriods object is never mutated.

Note
----
AnalysisPeriods defines one observation window per entity — it IS
the time window. Filtering by date here means keeping only entities
whose observation window falls within the given range, not clipping
the windows themselves. Use EpisodesFilter.to_obs_period() to clip
episodes to obs windows.
"""
from __future__ import annotations
import pandas as pd

from eventus.data_objects.analysis_periods import AnalysisPeriods
from eventus.types import DateBoundary

_ERROR = "[AnalysisPeriodFilter] Error"

_DEFAULT_BOUND = DateBoundary.INCLUSIVE


class AnalysisPeriodFilter:
    """
    I filter a validated AnalysisPeriods object. I am chainable.

    Each filter method returns a new AnalysisPeriodFilter so calls can
    be composed. Call .result to retrieve the filtered AnalysisPeriods.

    Parameters
    ----------
    obs_period : AnalysisPeriods
        A validated AnalysisPeriods object to filter.

    Examples
    --------
    >>> from eventus.cleaners import AnalysisPeriodFilter
    >>> from eventus.types import DateBoundary
    >>>
    >>> filtered = (
    ...     AnalysisPeriodFilter(obs)
    ...     .by_entities(my_entity_ids)
    ...     .by_dates(start="2022-01-01", end="2022-12-31")
    ...     .result
    ... )
    """

    # ── Attributes ───────────────────────────────────────────────────────
    _obs: AnalysisPeriods  # the current filtered AnalysisPeriods

    def __init__(self, obs_period: AnalysisPeriods) -> None:
        if not isinstance(obs_period, AnalysisPeriods):
            raise TypeError(
                f"{_ERROR}: obs_period must be an AnalysisPeriods object, "
                f"got {type(obs_period).__name__}"
            )
        self._obs = obs_period

    # ------------------------------------------------------------------ #
    # Properties
    # ------------------------------------------------------------------ #

    @property
    def result(self) -> AnalysisPeriods:
        """Return the filtered AnalysisPeriods object."""
        return self._obs

    # ------------------------------------------------------------------ #
    # Filter methods
    # ------------------------------------------------------------------ #

    def by_entities(self, entity_ids) -> "AnalysisPeriodFilter":
        """
        Keep only entities in the specified list.

        Parameters
        ----------
        entity_ids : list | set | pd.Series | np.ndarray
            Entity identifiers to keep.

        Returns
        -------
        AnalysisPeriodFilter
            Wrapping a new AnalysisPeriods with only matching entities.
        """
        col      = self._obs.semantics.entity_id_col
        mask     = self._obs.data[col].isin(entity_ids)
        filtered = self._obs.data[mask].copy()
        obj = AnalysisPeriods(
            filtered,
            self._obs.semantics,
            description=self._obs.description,
        )
        obj._how_built = self._obs.how_built + " (filtered)"
        return AnalysisPeriodFilter(obj)

    def by_dates(
        self,
        start:       str | pd.Timestamp | None = None,
        end:         str | pd.Timestamp | None = None,
        start_bound: DateBoundary = _DEFAULT_BOUND,
        end_bound:   DateBoundary = _DEFAULT_BOUND,
    ) -> "AnalysisPeriodFilter":
        """
        Keep only entities whose observation window falls within
        the given date range.

        Filters on obs_start against the start bound and obs_end
        against the end bound. This keeps entities whose entire
        window is contained within [start, end].

        Parameters
        ----------
        start : str | pd.Timestamp | None
            Lower bound — keep entities with obs_start >= start
            (or > if EXCLUSIVE). None means no lower bound.
        end : str | pd.Timestamp | None
            Upper bound — keep entities with obs_end <= end
            (or < if EXCLUSIVE). None means no upper bound.
        start_bound : DateBoundary
            INCLUSIVE (>=) or EXCLUSIVE (>). Default INCLUSIVE.
        end_bound : DateBoundary
            INCLUSIVE (<=) or EXCLUSIVE (<). Default INCLUSIVE.

        Returns
        -------
        AnalysisPeriodFilter
            Wrapping a new AnalysisPeriods with only matching entities.

        Raises
        ------
        ValueError
            If neither start nor end is provided.
            If start > end after parsing.
        """
        if start is None and end is None:
            raise ValueError(
                f"{_ERROR} in by_dates(): "
                f"at least one of start or end must be provided."
            )

        if start is not None:
            try:
                start = pd.Timestamp(start)
            except Exception:
                raise ValueError(
                    f"{_ERROR} in by_dates(): "
                    f"start={start!r} could not be parsed as a date."
                )

        if end is not None:
            try:
                end = pd.Timestamp(end)
            except Exception:
                raise ValueError(
                    f"{_ERROR} in by_dates(): "
                    f"end={end!r} could not be parsed as a date."
                )

        if start is not None and end is not None and start > end:
            raise ValueError(
                f"{_ERROR} in by_dates(): "
                f"start ({start.date()}) must be before end ({end.date()})."
            )

        sc  = self._obs.semantics.start_time_col
        ec  = self._obs.semantics.end_time_col
        df  = self._obs.data.copy()

        if start is not None:
            if start_bound == DateBoundary.INCLUSIVE:
                df = df[df[sc] >= start]
            else:
                df = df[df[sc] > start]

        if end is not None:
            if end_bound == DateBoundary.INCLUSIVE:
                df = df[df[ec] <= end]
            else:
                df = df[df[ec] < end]

        obj = AnalysisPeriods(
            df,
            self._obs.semantics,
            description=self._obs.description,
        )
        obj._how_built = self._obs.how_built + " (filtered)"
        return AnalysisPeriodFilter(obj)

    # ------------------------------------------------------------------ #
    # Dunder
    # ------------------------------------------------------------------ #

    def __len__(self) -> int:
        return len(self._obs)

    def __repr__(self) -> str:
        return (
            f"AnalysisPeriodFilter(\n"
            f"  obs_period : {self._obs!r}\n"
            f")"
        )
