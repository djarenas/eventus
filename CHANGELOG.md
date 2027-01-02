# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `AnalysisPeriodSemantics`, for the columns of an analysis period: the
  period in which each entity is analyzed.
- `entity_name` on semantics objects: what the entities are, such as
  `patients`. By default, the name of `entity_id_col`.
- `AnalysisPeriods`, which replaces `ObsPeriodPerEntity`: one period per
  entity, built from a calendar, an age window, `Episodes`, or `Events`. It
  says how it was built, and can hold a description.
- `Episodes.construct_from_events()`: an event plus a length, such as a
  30-day prescription.
- `Events.construct_from_episodes()`: the start or the end of each episode,
  such as a discharge.
- `RejectionStep`, `MergeStep`, and `ChangeStep`: what one cleaning step did
  to the rows and entities, and why.
- `FilterStep`: how many rows a filter left out, and why. Nothing is wrong
  with these rows, so they are apart from the rejected ones.
- `AnalysisPeriodsCleaner`, with its config and report, for periods that are
  already in the data. `several_periods` says what to do with an entity that
  has more than one: reject them, keep one, or make them one.
- `EpisodesCleaningReport` and `EventsCleaningReport`: the cleaning steps in
  order, with the config and the totals. They can be printed, and saved to
  YAML.
- `get_report()`, `get_log()`, `get_rejected_rows()`, and
  `get_changed_rows()` on the cleaners: what each step did, and what
  happened to each row. The report also says why rows were merged.
- `keep_original_rows` in the rules for merging: a column with the raw rows
  that went into each merged one.
- `build_from_dict()` on semantics objects and cleaner configs.
- `convert_to_dict()` on cleaner configs.
- `input_date_format` on cleaner configs: how the raw data writes its dates,
  such as `%m/%d/%Y`. The printed config and the report show how a date is
  read: `01/02/2022 is January 2, 2022`.
- `missing_names` on cleaner configs: how the raw data writes a missing
  value, such as `N/A` or `-99`. In the clean data it is a blank.
- `drop_columns_not_in_semantics` on cleaner configs: drop the columns that
  the semantics does not mention, before looking for duplicates. The report
  lists them, in the new `DropColumnsStep`. If `False` they are kept, and
  merging raises an error, since there is no rule for them.
- The cleaners check the `numeric` descriptor columns. Text such as `20.5`
  becomes a number, and what is not a number becomes a blank, which is in
  the report.
- `time_resolution` on semantics objects: `day` (default), `hour`, `minute`,
  or `second`. Only `day` is used so far; the others give a warning.

### Changed
- By default, the cleaners drop the columns that the semantics does not
  mention. They did it only when merging, and did not say so.
- Python 3.11 or later and pandas 3.0 or later are required.
- `EpisodeSemantics` and `EventSemantics` need named arguments.
- `to_yaml()` on semantics objects and cleaner configs is now
  `save_to_yaml()`.
- `EpisodesCleanerConfig` and `EventsCleanerConfig` need named arguments.
  Their date limits must be written like `2022-01-31`, with or without a
  time, and what is on or off must be `True` or `False`.
- The cleaner configs are now in `eventus.cleaners.configs`.
- In the cleaner configs, `causality_check` is now `causality_errors`,
  and both `merge` and `consolidate` are `merge_config`.
- `MergeConfig` is now `IntervalsMergeConfig`, and `EventConsolidateConfig`
  is `EventsMergeConfig`. They need named arguments, and `from_dict()` is
  `build_from_dict()`. `meaningful_gap_days` must be a whole number: 1.5 was
  read as 1.
- The printed report of the cleaners goes step by step.
- The cleaners raise an error if a column in the semantics is not in the
  data, or if dates are numbers and there is no `input_date_format`.
- The cleaners check causality before the date limits. A row can be rejected
  for more than one reason.
- A `date_ceiling` without a time includes the whole day.
- `ObsPeriodFilter` is now `AnalysisPeriodsFilter`.
- The filters are in `eventus.filters`. Each method returns the new data
  object, so there is no `.result`. `by_entities()` is now
  `keep_entities()`, `by_dates()` is `keep_dates()`, and `to_obs_period()`
  is `keep_inside_periods()`.
- Semantics errors name the class and, when built from YAML, the file.
- `Episodes` and `Events` read text dates only when written like
  `2022-01-31`, with or without a time. Other formats, numbers, and time
  zones raise an error. Times are rounded down to `time_resolution`, with a
  warning.

### Removed
- `normalize_dates` and `parse_dates` in the cleaner configs. Dates are
  always read, and `time_resolution` in the semantics says how precise they
  are.
- The rule `variance` for merged rows. The variance of a BMI is not a BMI,
  so it does not belong in that column. Use `mean`, `median`, `min`, or
  `max`.
- `rejected`, `modified`, `calc_report()`, and `quality_report_df()` on the
  cleaners. Use `get_rejected_rows()`, `get_changed_rows()`, and
  `get_report()`.
- `DateBoundary`, `start_bound`, and `end_bound` in the filters. The first
  and the last day are always kept.
- `ObsPeriodPerEntity`, replaced by `AnalysisPeriods`.
- `EpisodesPerEntity` and `EventsPerEntity`.

### Fixed
- A cleaner config with `merge` rules can be saved to YAML.
- Date limits given as numbers, or left empty, raise an error. They were
  read as 1970, or ignored.
- `keep_dates()` in the filters needs dates written like `2022-01-31`. The
  number 2022 was read as 1970, and `01/02/2022` as January 2.
- A misspelled name inside `merge_config` raises an error. Its rules were
  ignored.
- An empty `merge_config` in a YAML raises an error. Nothing was merged, and
  nothing said so.
- Merging a `numeric` column with no rule for it raises an error. The whole
  column became text: a BMI of 20 and one of 30 were `20 | 30`.
- An empty `also_defined_by` or `descriptor_cols` in the YAML of a semantics
  raises an error. Without the first, stays in two hospitals could be merged.
- Birth dates given as numbers no longer give periods counted from 1970.
- Merging and consolidating no longer drop rows with a blank
  `also_defined_by` column. These rows are now kept and never merged.
- A missing number no longer wipes out the others when rows are merged: the
  median of 20, a missing value, and 30 is 25. The report counts the merged
  rows where a value was missing.
- Merging and consolidating no longer hide a missing value: joined text has
  the word `MISSING`, such as `flu | MISSING`.
- Merging and consolidating no longer lose the ID and type columns. The
  values are joined, such as `S1 | S2`.
- Swapping the start and the end no longer loses the later date when every
  row is backwards.
- The cleaners read a column with more than one date format, such as
  `2022-01-31` and `2022-01-31 10:45`. The rows that were not like the first
  one were rejected.
- `EpisodesCleaner` with `causality_check: swap` rechecks `date_floor` and
  `date_ceiling` after the swap. Rows outside the limits are rejected.
- Removed `EventEpisodeResult`, which does not exist, from
  `eventus.intermediates.__all__`.

### Development
- Tests are organized into subfolders that mirror the package.
- Vignette tests fail, instead of skipping, when their data is missing.

## [0.1.0] - 2026-08-22

### Added
- Initial alpha release
- Core objects: Event, Episode, ObservationPeriod with semantic contracts
- Data objects: Episodes, Events, ObsPeriodPerEntity with validation
- Cleaners: EpisodesCleaner and EventsCleaner with transparent auditing
  - Per-row rejection tracking with reasons
  - Consolidation of same-date records
  - Full accounting reports (rejected, consolidated, kept)
- Filters: EpisodesFilter, EventsFilter, ObsPeriodFilter for subsetting
- Episode analysis:
  - Duration distributions with per-entity statistics
  - Coverage analysis: active/inactive days, gaps, activity over time
  - Stratification by descriptor columns
- Event analysis:
  - Volume: prevalence and count distributions
  - Timing: time to nth event, recency, inter-event gaps
  - Shape: burstiness, memory, density, center of mass
- Event co-occurrence analysis:
  - Presence: Fisher's exact test, prevalence ratio, 2×2 tables
  - Gap timing: nearest-neighbor gaps, permutation testing, KS test
  - Directionality: mean signed gaps, Wilcoxon signed-rank test
- Episode-event interaction: classification by temporal position
- CohortTimeline: validated container for aligned episodes, events, observation periods
- Visualization framework:
  - Stacked timeline plots with configurable colors/fonts
  - Episode duration histograms, KDE, violin plots
  - Event volume/timing/shape plots
  - Co-occurrence gap and directionality plots
  - YAML-based configuration for all visualizations
- Reproducibility:
  - All configuration via YAML (semantics, cleaning, analysis, visualization)
  - Full audit trails for cleaning decisions
  - Vignettes reproducing published workflows (10 chapters)
- Testing: Comprehensive test suite pinned to published results
- Documentation: Docstrings for all public classes, module READMEs

### Known Limitations
- Episode × Episode analyzers not yet implemented (planned v0.2)
- Bootstrap confidence intervals planned for v0.3
- Interactive visualization and descriptor-based filtering planned for future releases
- Async support not available

### Development
- Python 3.10, 3.11, 3.12 supported
- GitHub Actions CI testing on all supported versions
- Editable install with dev dependencies available
