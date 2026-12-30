"""
cleaner_base.py
Cleaner — the parent of IntervalsCleaner and EventsCleaner.
"""
from __future__ import annotations

import warnings
from abc import ABC, abstractmethod
from typing import Callable

import pandas as pd

import eventus.contracts as contracts
import eventus.date_utils as date_utils
import eventus.missing_utils as missing_utils
import eventus.number_utils as number_utils
from eventus.semantics.semantics_base import Semantics
import eventus.data_objects.data_objects_utils as utils
import eventus.cleaners.log_utils as log_utils
import eventus.cleaners.merge_utils as merge_utils
from eventus.data_objects.dated_records_base import DatedRecords
from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
from eventus.cleaners.tracked_rows import TrackedRows
from eventus.reports.change_step import ChangeStep
from eventus.reports.cleaning_report_base import CleaningReport
from eventus.reports.rejection_step import RejectionStep

_ERROR_PREFIX = "[Cleaner] Error"


class Cleaner(ABC):
    """
    I am what every cleaner has in common:
      1) the raw data, what its columns mean, and the rules,
      2) running the cleaning steps, in order,
      3) the steps that any kind of data can have,
      4) the report and the log.

    I am never created directly. A child says which steps it has and in
    what order, adds its own, and has its own __repr__.

    My constructor checks for:
      1) a DataFrame,
      2) the semantics and the config of my child,
      3) the entity, date, defining, descriptor, ID, and type columns,
      4) a merge_config that fits the semantics, if given,
      5) a rule to merge every column that is kept.

    Parameters
    ----------
    data : pd.DataFrame
        The raw data. I keep my own copy, and never change it.

    semantics : Semantics
        What the columns of data mean.

    config : CleanerConfig | None
        The rules to follow. If None, the default ones.
    """

    # ── Attributes ───────────────────────────────────────────────────────
    data:      pd.DataFrame           # the raw data, never changed
    semantics: Semantics              # column mappings
    config:    CleanerConfig          # the rules
    has_run:   bool                   # True once clean() has finished
    report:    CleaningReport | None  # what each step did. None until then
    log:       pd.DataFrame | None    # what happened to each row. Same

    # The classes I work with. Each child has its own.
    SEMANTICS   = Semantics
    CONFIG      = CleanerConfig
    REPORT      = CleaningReport
    DATA_OBJECT = DatedRecords  # what clean() returns

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: Semantics,
        config:    CleanerConfig | None = None,
    ) -> None:
        # the inputs are the right kind of object
        utils.validate_dataframe(data, _ERROR_PREFIX)
        utils.validate_semantics_type(
            semantics, self.SEMANTICS, _ERROR_PREFIX
        )
        if config is None:
            config = self.CONFIG()
        if not isinstance(config, self.CONFIG):
            raise TypeError(
                f"{_ERROR_PREFIX}: config must be of type "
                f"{self.CONFIG.__name__}, got {type(config).__name__}"
            )

        self.data      = data.copy(deep=True)
        self.semantics = semantics
        self.config    = config
        self.has_run   = False
        self.report    = None
        self.log       = None

        # every column that the semantics names is in the data
        utils.validate_columns_exist(
            data, self._list_columns(), _ERROR_PREFIX
        )

        # the rules for merging are about columns in the semantics, and no
        # column is left without one
        if config.merge_config is not None:
            try:
                config.merge_config.validate_against_semantics(semantics)
            except ValueError as e:
                raise ValueError(f"{_ERROR_PREFIX}: {e}") from e
            self._validate_every_column_can_merge()

    # ── Abstract methods: those each child must provide ───────────────────

    @abstractmethod
    def get_date_columns(self) -> dict[str, str]:
        """
        Return the date columns, each under the name it has in a reason.

        Must be written by the child class since each kind of data has its
        own: events have one date, and intervals have a start and an end.

        For example, {'start_date': 'admitted', 'end_date': 'discharged'}
        gives the reasons null_start_date and null_end_date.
        """
        raise NotImplementedError(
            f"{_ERROR_PREFIX}: get_date_columns() must be written by the "
            f"child class"
        )

    @abstractmethod
    def list_steps(self) -> list[Callable[[TrackedRows], None]]:
        """
        List my cleaning steps, in order. Each one takes the rows.

        Must be written by the child class since the steps are different
        depending on whether you are building an Events, or Episodes, ...
        """
        raise NotImplementedError(
            f"{_ERROR_PREFIX}: list_steps() must be written by the child "
            f"class"
        )

    @abstractmethod
    def __repr__(self) -> str:
        """Each child prints itself."""
        raise NotImplementedError(
            f"{_ERROR_PREFIX}: __repr__() must be written by the child class"
        )

    # ── Cleaning ──────────────────────────────────────────────────────────

    def clean(self) -> DatedRecords:
        """
        Run the cleaning steps, in order, and return the clean data.

        Afterwards, get_report() has what each step did, and get_log()
        what happened to each row. Warns if no rows are left.
        """
        # This object holds the rows while they are cleaned, and records what
        # happens to each one. It has its own copy, so self.data stays raw
        rows = TrackedRows(self.data, self.semantics)

        # Use the specific list_steps method of the child class
        # (Gosh, I love OOP)
        for run_step in self.list_steps():
            run_step(rows)

        self.report = self.REPORT(
            semantics=self.semantics, config=self.config, steps=rows.steps
        )
        self.log     = rows.log
        self.has_run = True

        if rows.data.empty:
            warnings.warn(
                f"[{type(self).__name__}] Warning: no rows are left after "
                f"cleaning. See why with .print_report()",
                UserWarning,
                stacklevel=2
            )
        return self.DATA_OBJECT._construct_from_cleaned(
            rows.data, self.semantics
        )

    # ── Results ───────────────────────────────────────────────────────────

    def get_report(self) -> CleaningReport:
        """Return what each step did, in counts. Run clean() first."""
        self._validate_has_run("report")
        return self.report

    def get_log(self) -> pd.DataFrame:
        """
        Return what happened to each row. Run clean() first.

        One line for each reason of each row that was rejected, changed,
        or merged. Rows that nothing happened to are not there.
        original_row is the position of the row in the raw data: 0, 1, 2...
        """
        self._validate_has_run("log")
        return self.log

    def get_rejected_rows(self) -> pd.DataFrame:
        """
        Return the raw rows that were rejected. Run clean() first.

        They are as in the raw data, with two more columns: cleaning_step
        and cleaning_reason. Two reasons are joined: 'this | that'. The
        index is original_row, as in the log.
        """
        return log_utils.find_raw_rows(
            self.data, self.get_log(), RejectionStep.ACTION
        )

    def get_changed_rows(self) -> pd.DataFrame:
        """
        Return the raw rows that were changed. Run clean() first.

        They are as they were before the change, with the same two columns
        and index as get_rejected_rows(). A row that was changed in two
        steps is there twice. One that was rejected later is there too.
        """
        return log_utils.find_raw_rows(
            self.data, self.get_log(), ChangeStep.ACTION
        )

    def print_report(self) -> None:
        """Print what each step did, and the totals. Run clean() first."""
        self.get_report().print_report()

    # ── Printing ──────────────────────────────────────────────────────────

    def _format_repr(self) -> str:
        """Lay out this cleaner for a child's __repr__, one item per line."""
        return (
            f"{type(self).__name__}(\n"
            f"  rows    : {len(self.data):,}\n"
            f"  config  : {type(self.config).__name__}\n"
            f"  has_run : {self.has_run}\n"
            f")"
        )

    # ── Helper methods ────────────────────────────────────────────────────

    def _validate_has_run(self, what: str) -> None:
        """Raise if clean() has not finished, so there are no results."""
        if not self.has_run:
            raise ValueError(
                f"[{type(self).__name__}] Error: there is no {what} yet. "
                f"Run .clean() first."
            )

    def _list_columns(self) -> list[str]:
        """List every column that the semantics names."""
        return [
            self.semantics.entity_id_col,
            *self.get_date_columns().values(),
            *self.semantics.metadata_cols,
            *merge_utils.find_label_cols(self.semantics)
        ]

    def _find_columns_not_in_semantics(self) -> list:
        """List the columns of the raw data that the semantics leaves out."""
        named = self._list_columns()
        return [col for col in self.data.columns if col not in named]

    def _validate_every_column_can_merge(self) -> None:
        """
        Raise if I must keep columns that there is no rule to merge.

        For when the config says to merge.
        """
        no_rule = self._find_columns_not_in_semantics()
        if no_rule and not self.config.drop_columns_not_in_semantics:
            raise ValueError(
                f"{_ERROR_PREFIX}: cannot merge and keep every column. The "
                f"semantics does not mention: "
                f"{', '.join(str(col) for col in no_rule)}. So there is no "
                f"rule to merge them. Set drop_columns_not_in_semantics to "
                f"True. For episodes and events, you can also add them to "
                f"descriptor_cols."
            )

    # ── Steps that any kind of data can have ──────────────────────────────

    def _replace_missing_names(self, rows: TrackedRows) -> None:
        """
        Write every missing value as in contracts.MISSING_VALUES.

        These are the missing_names of the config, and empty text, in the
        columns that the semantics names. Rows with no entity ID are for
        the next step, which rejects them.
        """
        names    = self.config.missing_names or []
        new_data = rows.data.copy()
        replaced = {}
        for col in self._list_columns():
            if col == self.semantics.entity_id_col:
                continue
            new_data[col] = missing_utils.replace_missing_names(
                rows.data[col], names
            )
            replaced[f"missing_in_{col}"] = (
                new_data[col].isna() & rows.data[col].notna()
            )
        rows.change(
            "missing_names",
            replaced,
            new_data,
            {"missing_names": names} if names else None
        )

    def _read_numbers(self, rows: TrackedRows) -> None:
        """
        Turn the numeric descriptor columns into real numbers.

        What is not a number becomes missing, and the row is kept. If the
        semantics has no numeric columns, I do nothing.
        """
        descriptors = self.semantics.descriptor_cols or {}
        new_data    = rows.data.copy()
        unreadable  = {}
        for col, descriptor in descriptors.items():
            if descriptor.type != "numeric":
                continue
            new_data[col] = number_utils.read_numbers(rows.data[col])
            unreadable[f"unreadable_{col}"] = (
                new_data[col].isna() & rows.data[col].notna()
            )
        if unreadable:
            rows.change("unreadable_numbers", unreadable, new_data)

    def _reject_missing_entity_ids(self, rows: TrackedRows) -> None:
        """Reject rows that do not say whose they are."""
        entity_ids = missing_utils.replace_missing_names(
            rows.data[self.semantics.entity_id_col],
            self.config.missing_names or []
        )
        rows.reject(
            "missing_entity_ids", {"null_entity_id": entity_ids.isna()}
        )

    def _read_dates(self, rows: TrackedRows) -> None:
        """
        Turn the date columns into real dates at the time_resolution.

        These are three steps: reject what cannot be read, and record what
        was written finer, or coarser, than the time_resolution.
        """
        date_format = self.config.input_date_format
        resolution  = self.semantics.time_resolution

        # Use the method from the specific child class
        date_cols   = self.get_date_columns()

        # 1) what cannot be read. Missing is not unreadable
        raw        = {}
        unreadable = {}
        for name, col in date_cols.items():
            column    = rows.data[col]
            raw[name] = date_utils.read_raw_dates(
                column,
                f"[{type(self).__name__}] Error",
                date_format,
                hint="Say how they are written with input_date_format in "
                "the config, e.g. '%Y%m%d'."
            )
            unreadable[f"unreadable_{name}"] = (
                raw[name]["dates"].isna()
                & ~missing_utils.find_missing(column)
            )
        settings = {}
        if date_format:
            settings = {
                "input_date_format": date_format,
                "date_example": date_utils.write_date_example(date_format)
            }
        rows.reject("unreadable_dates", unreadable, settings)

        # from here on, only the rows that are left
        new_data = rows.data.copy()
        finer    = pd.Series(False, index=new_data.index)
        coarser  = pd.Series(False, index=new_data.index)
        for name, col in date_cols.items():
            left    = raw[name].loc[new_data.index]
            dates   = left["dates"]
            rounded = date_utils.round_down_to_resolution(dates, resolution)
            finer   = finer | (dates.notna() & (rounded != dates))
            coarser = coarser | date_utils.find_coarser(
                left["written_as"], resolution
            )
            new_data[col] = rounded

        # 2) finer than the time_resolution: rounding down lost something
        settings = {"time_resolution": resolution}
        rows.change(
            "finer_than_resolution",
            {"rounded_down": finer},
            new_data,
            settings
        )
        # 3) coarser: no time was given, so it was read as midnight
        rows.change(
            "coarser_than_resolution",
            {"no_time_so_midnight": coarser},
            new_data,
            settings
        )

    def _reject_missing_dates(self, rows: TrackedRows) -> None:
        """Reject rows with any date missing."""
        missing = {
            f"null_{name}": missing_utils.find_missing(rows.data[col])
            for name, col in self.get_date_columns().items()
        }
        rows.reject("missing_dates", missing)

    def _reject_outside_date_limits(self, rows: TrackedRows) -> None:
        """Reject rows with any date before the floor or after the ceiling."""
        dates          = rows.data[list(self.get_date_columns().values())]
        floor, ceiling = self._read_date_limits()
        written        = contracts.DATE_FORMATS[
            self.semantics.time_resolution
        ]
        rows.reject(
            "outside_date_limits",
            {
                "before_date_floor":  (dates < floor).any(axis=1),
                "after_date_ceiling": (dates > ceiling).any(axis=1)
            },
            # the limits that were really used
            {
                "date_floor":   floor.strftime(written),
                "date_ceiling": ceiling.strftime(written)
            }
        )

    def _read_date_limits(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        """
        Read the date limits of the config, at the time_resolution.

        A ceiling covers all of the time it names: 2020-12-31 lasts until
        23:00 if the time_resolution is 'hour'.
        """
        resolution = self.semantics.time_resolution
        limits     = date_utils.read_raw_dates(
            pd.Series([self.config.date_floor, self.config.date_ceiling]),
            _ERROR_PREFIX
        )
        floor, ceiling = date_utils.round_down_to_resolution(
            limits["dates"], resolution
        )
        coarser = date_utils.find_coarser(limits["written_as"], resolution)
        if coarser[1]:
            named_time = pd.Timedelta(1, unit=limits["written_as"][1])
            one_unit   = pd.Timedelta(1, unit=resolution)
            ceiling    = ceiling + named_time - one_unit
        return floor, ceiling

    def _drop_columns_not_in_semantics(self, rows: TrackedRows) -> None:
        """
        Drop the columns that the semantics does not mention.

        This goes before the duplicates, so that two rows that differ only
        in one of these columns do not end up as the same row twice.
        """
        if not self.config.drop_columns_not_in_semantics:
            return
        rows.drop_columns(
            "columns_not_in_semantics",
            self._find_columns_not_in_semantics(),
            {"drop_columns_not_in_semantics": True}
        )

    def _reject_duplicates(self, rows: TrackedRows) -> None:
        """Reject rows that repeat an earlier one in every column left."""
        if not self.config.drop_duplicate_rows:
            return
        rows.reject(
            "duplicates",
            {"duplicate_row": rows.data.duplicated()},
            {"drop_duplicate_rows": True}
        )
