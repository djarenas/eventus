"""
intervals.py
Intervals — the parent of Episodes and AnalysisPeriods.
"""
from __future__ import annotations
import pandas as pd

import eventus.data_objects.data_objects_utils as utils
from eventus.data_objects.dated_records_base import DatedRecords
from eventus.date_utils import read_dates
from eventus.semantics.interval_semantics import IntervalSemantics

_ERROR_PREFIX = "[Intervals] Error"


class Intervals(DatedRecords):
    """
    I am what everything with a start and an end has in common.

    The parent constructor checks for:
      1) a DataFrame and a semantics object,
      2) the entity, defining, and descriptor columns.
    This level's constructor checks for:
      1) the semantics of my child,
      2) the start and end columns,
      3) every start and end in the right format,
      4) no missing entity ID, start, or end,
      5) no start after its end.

    I am never created directly. A child says which semantics it needs
    and what to do about bad rows, adds its own checks, and has its own
    __repr__.

    Parameters
    ----------
    data : pd.DataFrame
        One row per interval. I keep my own copy.

    semantics : IntervalSemantics
        What the columns of data mean.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from DatedRecords
    data:      pd.DataFrame       # validated rows, index reset
    semantics: IntervalSemantics  # column mappings and identity label

    # Populated at this level: none

    # The semantics I need. Each child has its own.
    SEMANTICS = IntervalSemantics

    # What to do about bad rows, at the end of an error. Each child has
    # its own.
    ERROR_HINT = ""

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: IntervalSemantics,
    ) -> None:
        # Parent constructor: DataFrame, semantics, and shared columns
        try:
            super().__init__(data, semantics)
        except (TypeError, ValueError) as e:
            # name this class too, and keep the original error
            raise type(e)(f"{_ERROR_PREFIX}: {e}") from e

        # the semantics is the one for my child
        utils.validate_semantics_type(
            semantics, self.SEMANTICS, _ERROR_PREFIX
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
            # a warning points at the user's line, past my child and me
            dates = read_dates(
                self.data[col], resolution, _ERROR_PREFIX, stacklevel=5
            )
            utils.validate_date_format(
                self.data[col],
                dates,
                resolution,
                self.ERROR_HINT,
                _ERROR_PREFIX,
            )
            self.data[col] = dates

        # no missing entity ID, start, or end
        utils.validate_no_missing(
            self.data,
            [entity_col, start_col, end_col],
            entity_col,
            self.ERROR_HINT,
            _ERROR_PREFIX,
        )

        # nothing starts after it ends
        utils.validate_start_before_end(
            self.data,
            start_col,
            end_col,
            entity_col,
            self.ERROR_HINT,
            _ERROR_PREFIX,
        )
