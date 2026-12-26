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
