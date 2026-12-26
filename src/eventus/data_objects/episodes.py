"""
episodes.py
Episodes — a boring, but validated, container for episode data.
"""
from __future__ import annotations
import pandas as pd

import eventus.data_objects.data_objects_utils as utils
import eventus.data_objects.offset_utils as offset_utils
from eventus.data_objects.dated_records_base import DatedRecords
from eventus.date_utils import read_dates
from eventus.semantics.episode_semantics import EpisodeSemantics

_ERROR_PREFIX = "[Episodes] Error"
_ERROR_HINT   = "Use EpisodesCleaner to handle these first."

# Column names, when the episodes are built from events
_START_COL = "episode_start"
_END_COL   = "episode_end"


class Episodes(DatedRecords):
    """
    A validated container for episode data.

    Holds a DataFrame of episodes with start and end times.
    Validates structure at construction. If an Episodes object exists,
    it is structurally sound; each entry has a start and end time, an
    entity ID, and proper start/end relationship.

    The parent constructor checks for:
      1) a DataFrame and a semantics object,
      2) the entity, defining, and descriptor columns.
    This level's constructor checks for:
      1) an EpisodeSemantics,
      2) the start and end columns, and the episode ID and type
         columns if there are any,
      3) every start and end in the right format,
      4) no missing entity ID, start, or end,
      5) no start after its end.

    Row-level cleaning is the responsibility of EpisodesCleaner. My
    constructors throw errors if the data is not of enough quality to
    build my object.

    Parameters
    ----------
    data : pd.DataFrame
        Structurally valid episode data. No nulls in entity_id,
        start_time, or end_time columns.
    semantics : EpisodeSemantics
        Column mapping for entity_id, start_time, end_time.

    Examples
    --------
    >>> # From clean data
    >>> episodes = Episodes(df, sem)

    >>> # From messy data — clean first
    >>> episodes = EpisodesCleaner(df, sem, config).clean()

    >>> # From events: each prescription lasts 30 days
    >>> episodes = Episodes.construct_from_events(prescriptions, 0, 30)
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from DatedRecords
    data:      pd.DataFrame      # validated episode rows, index reset
    semantics: EpisodeSemantics  # column mappings and identity label

    # Populated at this level: none

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: EpisodeSemantics,
    ) -> None:
        # Parent constructor: DataFrame, semantics, and shared columns
        try:
            super().__init__(data, semantics)
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics is for episodes
        utils.validate_semantics_type(
            semantics, EpisodeSemantics, _ERROR_PREFIX
        )

        entity_col = semantics.entity_id_col
        start_col  = semantics.start_time_col
        end_col    = semantics.end_time_col

        # the start and end columns, and any ID or type column, are there
        optional = [semantics.episode_id_col, semantics.episode_type_col]
        utils.validate_columns_exist(
            self.data,
            [start_col, end_col, *[col for col in optional if col]],
            _ERROR_PREFIX,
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

        # no episode starts after it ends
        utils.validate_start_before_end(
            self.data,
            start_col,
            end_col,
            entity_col,
            _ERROR_HINT,
            _ERROR_PREFIX,
        )

    # ------------------------------------------------------------------ #
    # Alternate constructors
    # ------------------------------------------------------------------ #

    @classmethod
    def construct_from_events(
        cls,
        events:       "Events",
        offset_start: int,
        offset_end:   int,
        unit:         str        = "days",
        identity:     str | None = None,
    ) -> "Episodes":
        """
        Build one episode around each event.

        The start and end are in episode_start and episode_end, which take
        the place of the event date. All other columns are kept. An entity
        can have many events, so its episodes can overlap.

        Parameters
        ----------
        events : Events
            Any number of events per entity.
        offset_start, offset_end : int
            Where the episode starts and ends, counted from the event.
            Negative is before the event. 0 and 30 is a prescription that
            lasts 30 days.
        unit : str
            'days' (default), 'months', or 'years'.
        identity : str | None
            Name of these episodes. By default, the name of the events
            followed by '_episode'.
        """
        # Events imports Episodes in the same way
        from eventus.data_objects.events import Events

        if not isinstance(events, Events):
            raise TypeError(
                f"{_ERROR_PREFIX}: construct_from_events needs an Events "
                f"object, got {type(events).__name__}"
            )
        offset_utils.validate_offsets(
            offset_start, offset_end, unit, _ERROR_PREFIX
        )

        old   = events.semantics
        dates = events.data[old.date_col]
        data  = events.data.drop(columns=old.date_col)
        taken = [col for col in (_START_COL, _END_COL) if col in data.columns]
        if taken:
            raise ValueError(
                f"{_ERROR_PREFIX}: the events already have {taken}. "
                f"Rename those columns first."
            )
        data[_START_COL] = offset_utils.add_offset(
            dates, offset_start, unit, _ERROR_PREFIX
        )
        data[_END_COL] = offset_utils.add_offset(
            dates, offset_end, unit, _ERROR_PREFIX
        )

        if identity is None and old.identity:
            identity = f"{old.identity}_episode"
        semantics = EpisodeSemantics(
            identity        = identity,
            entity_id_col   = old.entity_id_col,
            entity_name     = old.entity_name,
            start_time_col  = _START_COL,
            end_time_col    = _END_COL,
            also_defined_by = old.also_defined_by,
            descriptor_cols = old.descriptor_cols,
            episode_id_col  = old.event_id_col,
            time_resolution = old.time_resolution,
        )
        return cls(data, semantics)

    # ------------------------------------------------------------------ #
    # Dunder
    # ------------------------------------------------------------------ #

    def __repr__(self) -> str:
        return (
            f"Episodes(\n"
            f"  rows             : {len(self):,}\n"
            f"  unique entities  : {self.data[self.semantics.entity_id_col].nunique():,}\n"
            f"  entity_col       : '{self.semantics.entity_id_col}'\n"
            f"  start_col        : '{self.semantics.start_time_col}'\n"
            f"  end_col          : '{self.semantics.end_time_col}'\n"
            f")"
        )
