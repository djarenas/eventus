"""
dated_records_base.py
DatedRecords — the parent of Episodes, Events, and AnalysisPeriods.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

import eventus.data_objects.data_objects_utils as utils
from eventus.semantics.semantics_base import Semantics

_ERROR_PREFIX = "[DatedRecords] Error"


class DatedRecords(ABC):
    """
    I am what every data object in eventus has in common:
      1) a DataFrame and the semantics that explain it,
      2) the checks that the two fit together,
      3) copying and counting rows.

    I am never created directly. A child checks its own columns and
    dates, and has its own __repr__.

    Parameters
    ----------
    data : pd.DataFrame
        One row per record. I keep my own copy.

    semantics : Semantics
        What the columns of data mean.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    data:      pd.DataFrame  # validated rows, index reset
    semantics: Semantics     # column mappings and identity label

    # Main constructor
    def __init__(self, data: pd.DataFrame, semantics: Semantics) -> None:
        # both inputs are the right kind of object
        utils.validate_dataframe(data, _ERROR_PREFIX)
        utils.validate_semantics_type(semantics, Semantics, _ERROR_PREFIX)
        
        # the entity, defining, and descriptor columns are in the data
        utils.validate_columns_exist(
            data,
            [semantics.entity_id_col, *semantics.metadata_cols],
            _ERROR_PREFIX,
        )
        
        # Create a deep copy, so changes to the original do not reach this one
        self.data      = data.copy(deep=True).reset_index(drop=True)
        self.semantics = semantics

    # ── Alternate constructors ──────────────────────────────────────────────────────

    @classmethod
    def _construct_from_cleaned(
        cls, data: pd.DataFrame, semantics: Semantics
    ) -> "DatedRecords":
        """
        Bypass validation to construct a child from already-clean data.
        Only used internally — never call this on unvalidated data.
        """
        obj           = object.__new__(cls)
        obj.data      = data.copy().reset_index(drop=True)
        obj.semantics = semantics
        return obj

    def copy(self) -> "DatedRecords":
        """Return a copy, with its own DataFrame and the same semantics."""
        return self._construct_from_cleaned(self.data, self.semantics)

    # ── Counting and printing ─────────────────────────────────────────────

    def __len__(self) -> int:
        """Number of rows."""
        return len(self.data)

    @abstractmethod
    def __repr__(self) -> str:
        """Each child prints itself."""
