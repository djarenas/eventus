"""
analysis_periods.py
AnalysisPeriods — the period in which each entity is analyzed.
"""
from __future__ import annotations
import pandas as pd

import eventus.data_objects.data_objects_utils as utils
from eventus.data_objects.dated_records_base import DatedRecords
from eventus.date_utils import read_dates
from eventus.semantics.analysis_period_semantics import AnalysisPeriodSemantics

_ERROR_PREFIX = "[AnalysisPeriods] Error"
_ERROR_HINT   = "Fix or remove these rows first."

# The name of the periods when the semantics has no identity
_DEFAULT_IDENTITY = "general_entity"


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

    Examples
    --------
    >>> periods = AnalysisPeriods(df, sem)
    """

    # ── Attributes ───────────────────────────────────────────────────────
    # Inherited from DatedRecords
    data:      pd.DataFrame             # one row per entity, index reset
    semantics: AnalysisPeriodSemantics  # column mappings and identity label

    # Populated at this level
    _construction_path: str = "direct"  # records how this object was built

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: AnalysisPeriodSemantics,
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

    # ── Convenience properties ────────────────────────────────────────────

    @property
    def identity(self) -> str:
        """Name of these periods."""
        return self.semantics.identity or _DEFAULT_IDENTITY

    @property
    def construction_path(self) -> str:
        """How this object was built."""
        return self._construction_path

    # ── Copying ───────────────────────────────────────────────────────────

    def copy(self) -> "AnalysisPeriods":
        """Return a copy, which remembers how the original was built."""
        obj = super().copy()
        obj._construction_path = self._construction_path
        return obj

    # ── Printing ──────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        starts  = self.data[self.semantics.start_time_col]
        ends    = self.data[self.semantics.end_time_col]
        lengths = (ends - starts).dt.days
        return (
            f"AnalysisPeriods(\n"
            f"  identity           : '{self.identity}'\n"
            f"  construction_path  : '{self.construction_path}'\n"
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
