"""
episodes.py
Episodes — a boring, but validated, container for episode data.
"""
from __future__ import annotations
import pandas as pd

import eventus.data_objects.data_objects_utils as utils
from eventus.data_objects.dated_records_base import DatedRecords
from eventus.date_utils import read_dates
from eventus.semantics.episode_semantics import EpisodeSemantics

_ERROR_PREFIX = "[Episodes] Error"
_ERROR_HINT   = "Use EpisodesCleaner to handle these first."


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
