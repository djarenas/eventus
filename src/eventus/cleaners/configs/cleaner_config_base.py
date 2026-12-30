"""
cleaner_config_base.py
CleanerConfig — the parent of configurations for cleaning dated records in
the pipeline.
"""
from __future__ import annotations

import copy
import datetime
import warnings
from abc import ABC
from dataclasses import dataclass, fields
from typing import Any

import yaml

import eventus.date_utils as date_utils
from eventus.cleaners.configs.merge_config_base import MergeConfig
from eventus.contracts import DATE_FORMATS

_ERROR_PREFIX = "[CleanerConfig] Error"


@dataclass(kw_only=True)
class CleanerConfig(ABC):
    """
    I am what every cleaner config has in common:
    1) the rules that apply to all data (DatedRecords, events, episodes, ...),
    2) the validation of those rules,
    3) reading YAMLs,
    4) saving into YAMLs.

    I hold no data and clean nothing; I tell the cleaner class how to do it.

    I am never created directly. A child adds its own rules as dataclass
    fields, checks them, and has its own __repr__.

    In construction, every argument must be named.

    Parameters
    ----------
    input_date_format : str | None
        How the raw data writes its dates, e.g. '%m/%d/%Y'. It must have a
        year, a month, and a day. None (default): as in DATE_FORMATS, e.g.
        2010-01-31.

    missing_names : list | None
        How the raw data writes a missing value, e.g. ['N/A', -99]. They
        must match exactly, except for spaces around them. Empty text is
        always missing. None (default): only empty text.

    drop_columns_not_in_semantics : bool
        Drop the columns that the semantics does not mention. Default
        True. If False they are kept, but then the rows cannot be merged:
        there are no rules for those columns.

    drop_duplicate_rows : bool
        Reject repeated rows. Default True.

    date_floor : str
        Reject rows before this date. Default '1920-01-01'.

    date_ceiling : str
        Reject rows after this date. Default '2100-01-01'.

    merge_config : MergeConfig | None
        How to merge rows into one, after all other cleaning. Each child
        has its own class for it. None (default): do not merge.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    input_date_format:   str | None  = None
    missing_names:       list | None = None
    drop_columns_not_in_semantics: bool = True
    drop_duplicate_rows: bool        = True
    date_floor:          str         = "1920-01-01"
    date_ceiling:        str         = "2100-01-01"
    merge_config:        MergeConfig | None = None

    # Fields that are configs themselves, and their class. Each child says
    # which class. For example, IntervalsCleanerConfig has
    #
    #     NESTED_CONFIGS = {"merge_config": IntervalsMergeConfig}
    #
    # so this part of its YAML becomes an IntervalsMergeConfig:
    #
    #     merge_config:
    #       meaningful_gap_days: 1
    #       descriptor_cols:
    #         icd10_condition: unique
    NESTED_CONFIGS = {"merge_config": MergeConfig}

    def __post_init__(self) -> None:
        # Check no one built an object from this abstract class
        if type(self) is CleanerConfig:
            raise TypeError(
                f"{_ERROR_PREFIX}: CleanerConfig is a parent class. "
                f"Use EpisodesCleanerConfig, EventsCleanerConfig, or "
                f"AnalysisPeriodsCleanerConfig."
            )
        # Dropping columns, and duplicates, is on or off
        self._validate_true_or_false(
            "drop_columns_not_in_semantics", _ERROR_PREFIX
        )
        self._validate_true_or_false("drop_duplicate_rows", _ERROR_PREFIX)

        # If given, the date format has a year, a month, and a day
        self._validate_input_date_format()

        # If given, the missing names are a list of text or numbers
        self._validate_missing_names()

        # The date limits are in one of the DATE_FORMATS, and in order
        floor   = self._read_date_limit("date_floor")
        ceiling = self._read_date_limit("date_ceiling")
        if floor >= ceiling:
            raise ValueError(
                f"{_ERROR_PREFIX}: date_floor ({self.date_floor}) must be "
                f"before date_ceiling ({self.date_ceiling})"
            )

        # if given, a nested config is of its class
        for name, expected in self.NESTED_CONFIGS.items():
            val = getattr(self, name)
            if val is not None and not isinstance(val, expected):
                raise TypeError(
                    f"{_ERROR_PREFIX}: '{name}' must be of type "
                    f"{expected.__name__} or None, "
                    f"got {type(val).__name__}"
                )

        # YAML reads an unquoted 2010-01-01 as a date. Keep it as text
        self.date_floor   = str(self.date_floor)
        self.date_ceiling = str(self.date_ceiling)

    # ── Alternate Constructors ────────────────────────────────────────────

    @classmethod
    def build_from_dict(cls, data_dict: dict) -> "CleanerConfig":
        """
        Build this config from a dictionary.

        Parameters
        ----------
        data_dict : dict
            Its keys are the child's parameters. Those left out keep
            their default.
        """
        # name the class being built, not the parent
        error_prefix = f"[{cls.__name__}] Error"

        if not isinstance(data_dict, dict):
            raise ValueError(
                f"{error_prefix}: must be a mapping, "
                f"got {type(data_dict).__name__}"
            )

        valid   = {f.name for f in fields(cls)}
        unknown = set(data_dict.keys()) - valid
        if unknown:
            raise ValueError(
                f"{error_prefix}: unrecognized fields: "
                f"{sorted(unknown, key=str)}. "
                f"Valid fields: {sorted(valid)}"
            )

        # a copy, so the dictionary passed in is not changed
        cfg = dict(data_dict)

        # Build the nested configs from raw dicts
        for name, nested in cls.NESTED_CONFIGS.items():
            if name not in cfg:
                continue
            # did they want it or not? Do not guess
            if cfg[name] in (None, {}):
                raise ValueError(
                    f"{error_prefix}: {name!r} is empty. Write its rules, or "
                    f"leave it out if you do not want to merge."
                )
            try:
                cfg[name] = nested.build_from_dict(cfg[name])
            except (TypeError, ValueError) as e:
                # name this class too, and keep the original error
                raise type(e)(f"{error_prefix}: {e}") from e

        return cls(**cfg)

    @classmethod
    def build_from_yaml(cls, path) -> "CleanerConfig":
        """
        Build this config from a YAML file.

        Parameters
        ----------
        path : str | pathlib.Path
            Path to the YAML file. Its keys are the child's parameters.
        """
        with open(path, "r") as f:
            data_dict = yaml.safe_load(f)

        try:
            return cls.build_from_dict(data_dict)
        except (TypeError, ValueError) as e:
            # name the file too, and keep the original error
            raise type(e)(f"In '{path}': {e}") from e

    # ── Saving ────────────────────────────────────────────────────────────

    def convert_to_dict(self) -> dict[str, Any]:
        """
        Convert this config to a dictionary.

        Its keys are the child's parameters. All are there, so the record
        is complete, except for nested configs that are not set.
        """
        out: dict[str, Any] = {}
        for f in fields(self):
            val = getattr(self, f.name)
            if f.name in self.NESTED_CONFIGS:
                if val is None:
                    continue
                val = val.convert_to_dict()
            # a copy, so nobody else can change my lists
            out[f.name] = copy.copy(val)
        return out

    def save_to_yaml(self, path) -> None:
        """
        Save this config to a YAML file.

        Parameters
        ----------
        path : str | pathlib.Path
            Where to write the file.
        """
        # to text first, so a failure does not leave half a file
        text = yaml.safe_dump(self.convert_to_dict(), sort_keys=False)
        with open(path, "w") as f:
            f.write(text)

    # ── Printing ──────────────────────────────────────────────────────────

    def _format_repr(self) -> str:
        """Lay out all the rules for a child's __repr__, one per line."""
        lines = []
        for f in fields(self):
            # a nested config has several lines, so move them in too
            val = repr(getattr(self, f.name)).replace("\n", "\n  ")
            # show how the dates will be read
            if f.name == "input_date_format" and self.input_date_format:
                example = date_utils.write_date_example(
                    self.input_date_format
                )
                val += f"  ({example})"
            lines.append(f"  {f.name:<20}: {val}\n")
        return f"{type(self).__name__}(\n{''.join(lines)})"

    # HELPER METHODS

    def _validate_true_or_false(self, name: str, error_prefix: str) -> None:
        """Raise if the field called name is not True or False."""
        val = getattr(self, name)
        if not isinstance(val, bool):
            raise TypeError(
                f"{error_prefix}: '{name}' must be True or False, "
                f"got {type(val).__name__} {val!r}"
            )

    def _validate_input_date_format(self) -> None:
        """Raise if dates written in input_date_format cannot be read."""
        date_format = self.input_date_format
        if date_format is None:
            return
        if not isinstance(date_format, str):
            raise TypeError(
                f"{_ERROR_PREFIX}: 'input_date_format' must be text such as "
                f"'%m/%d/%Y', got {type(date_format).__name__} "
                f"{date_format!r}"
            )
        # write a date in this format, and see if the same date comes back
        sample = datetime.date(2001, 11, 22)
        try:
            text = sample.strftime(date_format)
            with warnings.catch_warnings():
                # Python warns when there is no year. The error below says it
                warnings.simplefilter("ignore")
                read = datetime.datetime.strptime(text, date_format).date()
        except ValueError:
            read = None
        if read != sample:
            raise ValueError(
                f"{_ERROR_PREFIX}: 'input_date_format' must have a year, a "
                f"month, and a day, such as '%m/%d/%Y', "
                f"got {date_format!r}"
            )

    def _validate_missing_names(self) -> None:
        """Raise if missing_names is not a list of text or numbers."""
        names = self.missing_names
        if names is None:
            return
        if not isinstance(names, list):
            raise TypeError(
                f"{_ERROR_PREFIX}: 'missing_names' must be a list such as "
                f"['N/A', -99], got {type(names).__name__} {names!r}"
            )
        for name in names:
            # YAML reads an unquoted no as False, and an empty one as None
            if isinstance(name, bool) or not isinstance(
                name, (str, int, float)
            ):
                raise TypeError(
                    f"{_ERROR_PREFIX}: 'missing_names' must be text or "
                    f"numbers, got {type(name).__name__} {name!r}. In a "
                    f"YAML, put quotes around text such as 'no' or 'null'"
                )

    def _read_date_limit(self, name: str) -> datetime.datetime:
        """
        Read the date limit called name.

        Raise if it is not written in one of the DATE_FORMATS. Whether it
        fits the time_resolution is for the cleaner to check: that is in
        the semantics, which I do not know.
        """
        val = getattr(self, name)
        if not isinstance(val, (str, datetime.date)):
            raise TypeError(
                f"{_ERROR_PREFIX}: '{name}' must be a date such as "
                f"'2010-01-01', got {type(val).__name__} {val!r}"
            )
        for date_format in DATE_FORMATS.values():
            try:
                date = datetime.datetime.strptime(str(val), date_format)
            except ValueError:
                continue
            # strptime also reads 2010-1-1, so write it back and compare
            if date.strftime(date_format) == str(val):
                return date
        raise ValueError(
            f"{_ERROR_PREFIX}: '{name}' must be a date such as "
            f"'2010-01-01' or '2010-01-01 08:30', got {str(val)!r}"
        )
