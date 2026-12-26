"""
events.py
Events — a validated collection of point-in-time events.
"""
from __future__ import annotations
import pandas as pd

import eventus.data_objects.data_objects_utils as utils
from eventus.data_objects.dated_records_base import DatedRecords
from eventus.date_utils import read_dates
from eventus.semantics.event_semantics import EventSemantics

_ERROR_PREFIX = "[Events] Error"
_ERROR_HINT   = "Use EventsCleaner to handle these first."

# Column name, when the events are built from episodes
_DATE_COL = "event_date"


class Events(DatedRecords):
    """
    A validated collection of point-in-time events.

    Events are instantaneous episodes — they have an entity and a date
    but no end date.  They can be merged when the events have
    the same date and the same defining columns. Unlike Episodes,
    there is no duration, no causality check, and no overlap merging.

    If it exists, it is complete.

    The parent constructor checks for:
      1) a DataFrame and a semantics object,
      2) the entity, defining, and descriptor columns.
    This level's constructor checks for:
      1) an EventSemantics,
      2) the date column, and the event ID column if there is one,
      3) every date in the right format,
      4) no missing entity ID or date.

    Use EventsCleaner to handle messy raw data before constructing this object.

    Attributes
    ----------
    data : pd.DataFrame
        Validated events. Dates are rounded down to time_resolution.
    semantics : EventSemantics
        Column mappings and identity label.

    Examples
    --------
    >>> sem  = EventSemantics(
    ...     entity_id_col = "patient_id",
    ...     date_col      = "ed_visit_date",
    ...     identity      = "ed_visit",
    ... )
    >>> occs = Events(df, sem)
    >>> print(occs)

    >>> # From episodes: each hospital stay ends in a discharge
    >>> discharges = Events.construct_from_episodes(stays, which="end")
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from DatedRecords
    data:      pd.DataFrame    # validated event rows, index reset
    semantics: EventSemantics  # column mappings and identity label

    # Populated at this level: none

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: EventSemantics,
    ) -> None:
        # Parent constructor: DataFrame, semantics, and shared columns
        try:
            super().__init__(data, semantics)
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics is for events
        utils.validate_semantics_type(
            semantics, EventSemantics, _ERROR_PREFIX
        )

        entity_col = semantics.entity_id_col
        date_col   = semantics.date_col

        # the date column, and any event ID column, are there
        optional = [semantics.event_id_col]
        utils.validate_columns_exist(
            self.data,
            [date_col, *[col for col in optional if col]],
            _ERROR_PREFIX,
        )

        # every date is in the right format
        resolution = semantics.time_resolution
        dates = read_dates(self.data[date_col], resolution, _ERROR_PREFIX)
        utils.validate_date_format(
            self.data[date_col],
            dates,
            resolution,
            _ERROR_HINT,
            _ERROR_PREFIX,
        )
        self.data[date_col] = dates

        # no missing entity ID or date
        utils.validate_no_missing(
            self.data,
            [entity_col, date_col],
            entity_col,
            _ERROR_HINT,
            _ERROR_PREFIX,
        )

    # ------------------------------------------------------------------ #
    # Alternate constructors
    # ------------------------------------------------------------------ #

    @classmethod
    def construct_from_episodes(
        cls,
        episodes: "Episodes",
        which:    str,
        identity: str | None = None,
    ) -> "Events":
        """
        Build one event from the start, or the end, of each episode.

        The date is in event_date, which takes the place of the start and
        end. All other columns are kept.

        Parameters
        ----------
        episodes : Episodes
            Any number of episodes per entity.
        which : str
            'start' or 'end'. The start of a hospital stay is an
            admission, and the end is a discharge.
        identity : str | None
            Name of these events. By default, the name of the episodes
            followed by '_start' or '_end'.
        """
        # Episodes imports Events in the same way
        from eventus.data_objects.episodes import Episodes

        if not isinstance(episodes, Episodes):
            raise TypeError(
                f"{_ERROR_PREFIX}: construct_from_episodes needs an "
                f"Episodes object, got {type(episodes).__name__}"
            )
        if which not in ("start", "end"):
            raise ValueError(
                f"{_ERROR_PREFIX}: which must be 'start' or 'end', "
                f"got {which!r}"
            )

        old   = episodes.semantics
        dates = {"start": old.start_time_col, "end": old.end_time_col}
        data  = episodes.data.drop(columns=list(dates.values()))
        if _DATE_COL in data.columns:
            raise ValueError(
                f"{_ERROR_PREFIX}: the episodes already have "
                f"{[_DATE_COL]}. Rename that column first."
            )
        data[_DATE_COL] = episodes.data[dates[which]]

        if identity is None and old.identity:
            identity = f"{old.identity}_{which}"
        semantics = EventSemantics(
            identity        = identity,
            entity_id_col   = old.entity_id_col,
            entity_name     = old.entity_name,
            date_col        = _DATE_COL,
            also_defined_by = old.also_defined_by,
            descriptor_cols = old.descriptor_cols,
            event_id_col    = old.episode_id_col,
            time_resolution = old.time_resolution,
        )
        return cls(data, semantics)

    # ------------------------------------------------------------------ #
    # Dunder
    # ------------------------------------------------------------------ #

    def __repr__(self) -> str:
        return (
            f"Events(\n"
            f"  identity        : {self.semantics.identity!r}\n"
            f"  rows            : {len(self):,}\n"
            f"  unique entities : {self.data[self.semantics.entity_id_col].nunique():,}\n"
            f"  entity_col      : '{self.semantics.entity_id_col}'\n"
            f"  date_col        : '{self.semantics.date_col}'\n"
            f")"
        )
