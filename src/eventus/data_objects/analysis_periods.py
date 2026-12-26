"""
analysis_periods.py
AnalysisPeriods — the period in which each entity is analyzed.
"""
from __future__ import annotations
import pandas as pd

import eventus.data_objects.analysis_periods_utils as period_utils
import eventus.data_objects.data_objects_utils as utils
import eventus.data_objects.offset_utils as offset_utils
from eventus.data_objects.dated_records_base import DatedRecords
from eventus.data_objects.episodes import Episodes
from eventus.data_objects.events import Events
from eventus.date_utils import read_dates
from eventus.semantics.analysis_period_semantics import AnalysisPeriodSemantics
from eventus.semantics.event_semantics import EventSemantics

_ERROR_PREFIX = "[AnalysisPeriods] Error"
_ERROR_HINT   = "Fix or remove these rows first."

# The name of the periods when the semantics has no identity
_DEFAULT_IDENTITY = "general_entity"

# Column names, when the periods are built from something else
_START_COL = "analysis_start"
_END_COL   = "analysis_end"


class AnalysisPeriods(DatedRecords):
    """
    A validated container for analysis periods.

    An analysis period is the period in which an entity is analyzed.
    There is one row per entity.

    It is perfectly reasonable for different entities to have different
    analysis periods. For example, you may be interested in the 18th to
    20th years of life of many people, or in the failures of devices that
    were set up at different times.

    If it exists, it is complete.

    The parent constructor checks for:
      1) a DataFrame and a semantics object,
      2) the entity column.
    This level's constructor checks for:
      1) an AnalysisPeriodSemantics,
      2) the start and end columns,
      3) every start and end in the right format,
      4) no missing entity ID, start, or end,
      5) no start after its end,
      6) one row per entity,
      7) at least one entity.

    Parameters
    ----------
    data : pd.DataFrame
        One row per entity, with its start and end.
    semantics : AnalysisPeriodSemantics
        Column mapping for entity_id, start_time, end_time. Its identity
        names the periods. If it has none, the name is 'general_entity'.
    description : str | None
        Why these periods, in your own words. Shown when printed.

    Examples
    --------
    >>> # From a DataFrame that already has the periods
    >>> periods = AnalysisPeriods(df, sem)

    >>> # The same dates for everyone
    >>> periods = AnalysisPeriods.construct_from_calendar(
    ...     entity_ids = [1, 2, 3],
    ...     start      = "2022-01-01",
    ...     end        = "2022-12-31",
    ...     entity_col = "patient_id",
    ...     identity   = "medicaid_2022",
    ... )

    >>> # Around an event: a year before and after each diagnosis
    >>> periods = AnalysisPeriods.construct_from_events(
    ...     diagnoses, offset_start=-365, offset_end=365
    ... )
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from DatedRecords
    data:      pd.DataFrame             # one row per entity, index reset
    semantics: AnalysisPeriodSemantics  # column mappings and identity label

    # Populated at this level
    _how_built:   str        = "given directly"  # written by this class
    _description: str | None = None              # written by the user

    def __init__(
        self,
        data:        pd.DataFrame,
        semantics:   AnalysisPeriodSemantics,
        description: str | None = None,
    ) -> None:
        # Parent constructor: DataFrame, semantics, and entity column
        try:
            super().__init__(data, semantics)
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics is for analysis periods
        utils.validate_semantics_type(
            semantics, AnalysisPeriodSemantics, _ERROR_PREFIX
        )

        entity_col = semantics.entity_id_col
        start_col  = semantics.start_time_col
        end_col    = semantics.end_time_col

        # the start and end columns are there
        utils.validate_columns_exist(
            self.data, [start_col, end_col], _ERROR_PREFIX
        )

        # every start and end is in the right format
        resolution = semantics.time_resolution
        for col in [start_col, end_col]:
            dates = read_dates(self.data[col], resolution, _ERROR_PREFIX)
            utils.validate_date_format(
                self.data[col],
                dates,
                resolution,
                _ERROR_HINT,
                _ERROR_PREFIX,
            )
            self.data[col] = dates

        # no missing entity ID, start, or end
        utils.validate_no_missing(
            self.data,
            [entity_col, start_col, end_col],
            entity_col,
            _ERROR_HINT,
            _ERROR_PREFIX,
        )

        # no period starts after it ends
        utils.validate_start_before_end(
            self.data,
            start_col,
            end_col,
            entity_col,
            _ERROR_HINT,
            _ERROR_PREFIX,
        )

        # one row per entity
        utils.validate_one_row_per_entity(
            self.data, entity_col, _ERROR_PREFIX
        )

        # at least one entity
        utils.validate_not_empty(self.data, _ERROR_PREFIX)

        self._description = description

    # ── Convenience properties ────────────────────────────────────────────

    @property
    def identity(self) -> str:
        """Name of these periods."""
        return self.semantics.identity or _DEFAULT_IDENTITY

    @property
    def how_built(self) -> str:
        """How this object was built, written by the object itself."""
        return self._how_built

    @property
    def description(self) -> str | None:
        """Why these periods, in the words of the user."""
        return self._description

    # ── Alternate constructors ────────────────────────────────────────────

    @classmethod
    def construct_from_calendar(
        cls,
        entity_ids:  list,
        start:       str,
        end:         str,
        entity_col:  str,
        identity:    str | None = None,
        description: str | None = None,
        entity_name: str | None = None,
    ) -> "AnalysisPeriods":
        """
        Build the same period for every entity.

        Parameters
        ----------
        entity_ids : list
            The entities, each only once.
        start, end : str
            First and last day of the period, e.g. '2022-01-31'.
        entity_col : str
            Name for the entity column.
        identity : str | None
            Name of these periods.
        description : str | None
            Why these periods, in your own words.
        entity_name : str | None
            What the entities are, e.g. 'patients'.
        """
        first = period_utils.read_one_date(start, "start", _ERROR_PREFIX)
        last  = period_utils.read_one_date(end, "end", _ERROR_PREFIX)
        if first > last:
            raise ValueError(
                f"{_ERROR_PREFIX}: start ({first.date()}) must not be after "
                f"end ({last.date()})"
            )
        data = pd.DataFrame({entity_col: list(entity_ids)})
        data[_START_COL] = first
        data[_END_COL]   = last
        return cls._build(
            data,
            entity_col,
            entity_name,
            f"{first.date()} to {last.date()}, same for everyone",
            identity,
            description,
        )

    @classmethod
    def construct_from_events(
        cls,
        events:       Events,
        offset_start: int,
        offset_end:   int,
        unit:         str        = "days",
        identity:     str | None = None,
        description:  str | None = None,
    ) -> "AnalysisPeriods":
        """
        Build a period around the event of each entity.

        Parameters
        ----------
        events : Events
            One event per entity.
        offset_start, offset_end : int
            Where the period starts and ends, counted from the event.
            Negative is before the event. -365 and 365 is from a year
            before to a year after; 30 and 90 starts 30 days after.
        unit : str
            'days' (default), 'months', or 'years'.
        identity : str | None
            Name of these periods.
        description : str | None
            Why these periods, in your own words.
        """
        if not isinstance(events, Events):
            raise TypeError(
                f"{_ERROR_PREFIX}: construct_from_events needs an Events "
                f"object, got {type(events).__name__}"
            )
        offset_utils.validate_offsets(
            offset_start, offset_end, unit, _ERROR_PREFIX
        )
        entity_col = events.semantics.entity_id_col
        utils.validate_one_row_per_entity(
            events.data,
            entity_col,
            f"{_ERROR_PREFIX}: each entity must have only one event",
        )

        dates = events.data[events.semantics.date_col]
        data  = pd.DataFrame({
            entity_col: events.data[entity_col],
            _START_COL: offset_utils.add_offset(
                dates, offset_start, unit, _ERROR_PREFIX
            ),
            _END_COL: offset_utils.add_offset(
                dates, offset_end, unit, _ERROR_PREFIX
            ),
        })
        return cls._build(
            data,
            entity_col,
            events.semantics.entity_name,
            period_utils.describe_offsets(
                offset_start, offset_end, unit, events.semantics.identity
            ),
            identity,
            description,
            events.semantics.time_resolution,
        )

    @classmethod
    def construct_from_age_window(
        cls,
        entity_df:   pd.DataFrame,
        dob_col:     str,
        age_start:   int,
        age_end:     int,
        entity_col:  str,
        age_unit:    str        = "years",
        identity:    str | None = None,
        description: str | None = None,
        entity_name: str | None = None,
    ) -> "AnalysisPeriods":
        """
        Build the period in which each entity is between two ages.

        A birth is an event, so this is construct_from_events on births.

        Parameters
        ----------
        entity_df : pd.DataFrame
            One row per entity, with its date of birth.
        dob_col : str
            Column with the date of birth.
        age_start, age_end : int
            The period goes from the day an entity turns age_start to the
            day it turns age_end.
        entity_col : str
            Column identifying the entity.
        age_unit : str
            'years' (default) or 'months'.
        identity : str | None
            Name of these periods.
        description : str | None
            Why these periods, in your own words.
        entity_name : str | None
            What the entities are, e.g. 'patients'.
        """
        period_utils.validate_ages(
            age_start, age_end, age_unit, _ERROR_PREFIX
        )
        try:
            births = Events(
                entity_df,
                EventSemantics(
                    identity      = "birth",
                    entity_id_col = entity_col,
                    entity_name   = entity_name,
                    date_col      = dob_col,
                ),
            )
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        obj = cls.construct_from_events(
            births, age_start, age_end, age_unit, identity, description
        )
        obj._how_built = f"ages {age_start} to {age_end} {age_unit}"
        return obj

    @classmethod
    def construct_from_episodes(
        cls,
        episodes:    Episodes,
        identity:    str | None = None,
        description: str | None = None,
    ) -> "AnalysisPeriods":
        """
        Build a period from the first start to the last end of the
        episodes of each entity.

        Parameters
        ----------
        episodes : Episodes
            Any number of episodes per entity.
        identity : str | None
            Name of these periods.
        description : str | None
            Why these periods, in your own words.
        """
        if not isinstance(episodes, Episodes):
            raise TypeError(
                f"{_ERROR_PREFIX}: construct_from_episodes needs an "
                f"Episodes object, got {type(episodes).__name__}"
            )
        semantics  = episodes.semantics
        entity_col = semantics.entity_id_col
        by_entity  = episodes.data.groupby(entity_col)
        data = pd.DataFrame({
            _START_COL: by_entity[semantics.start_time_col].min(),
            _END_COL:   by_entity[semantics.end_time_col].max(),
        }).reset_index()
        name = f"'{semantics.identity}'" if semantics.identity else "episodes"
        return cls._build(
            data,
            entity_col,
            semantics.entity_name,
            f"first start to last end of {name}",
            identity,
            description,
            semantics.time_resolution,
        )

    @classmethod
    def _build(
        cls,
        data:            pd.DataFrame,
        entity_col:      str,
        entity_name:     str | None,
        how_built:       str,
        identity:        str | None,
        description:     str | None,
        time_resolution: str = "day",
    ) -> "AnalysisPeriods":
        """Last step of every alternate constructor."""
        semantics = AnalysisPeriodSemantics(
            identity        = identity,
            entity_id_col   = entity_col,
            entity_name     = entity_name,
            start_time_col  = _START_COL,
            end_time_col    = _END_COL,
            time_resolution = time_resolution,
        )
        obj = cls(data, semantics, description)
        obj._how_built = how_built
        period_utils.warn_future_dates(
            obj.data, _START_COL, _END_COL, entity_col
        )
        return obj

    # ── Copying ───────────────────────────────────────────────────────────

    def copy(self) -> "AnalysisPeriods":
        """Return a copy, which remembers how the original was built."""
        obj = super().copy()
        obj._how_built   = self._how_built
        obj._description = self._description
        return obj

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        starts  = self.data[self.semantics.start_time_col]
        ends    = self.data[self.semantics.end_time_col]
        lengths = (ends - starts).dt.days
        # the description is shown only if there is one
        description = ""
        if self.description:
            description = f"  description        : {self.description}\n"
        return (
            f"AnalysisPeriods(\n"
            f"  identity           : '{self.identity}'\n"
            f"  how_built          : {self.how_built}\n"
            f"{description}"
            f"  entity_col         : '{self.semantics.entity_id_col}'\n"
            f"  start_col          : '{self.semantics.start_time_col}'\n"
            f"  end_col            : '{self.semantics.end_time_col}'\n"
            f"  total_entities     : {len(self):,}\n"
            f"  period_length_mean : {lengths.mean():.1f} days\n"
            f"  period_length_min  : {int(lengths.min())} days\n"
            f"  period_length_max  : {int(lengths.max())} days\n"
            f"  earliest_start     : {starts.min().date()}\n"
            f"  latest_end         : {ends.max().date()}\n"
            f")"
        )
