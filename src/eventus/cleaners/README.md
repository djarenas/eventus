# eventus.cleaners

Transparent, auditable pipelines for preparing raw data and subsetting
validated data objects. The cleaners module contains two distinct
families of classes with different responsibilities:

**Cleaners** — transform raw DataFrames into validated data objects.
Every decision is recorded. Nothing is silent.

**Filters** — subset validated data objects by entity or date.
Chainable. The original object is never mutated.

---

## Why cleaners exist

An eventus data object will not construct from dirty data. This is by
design — a data object that exists is guaranteed to be structurally
sound. The cleaners are the required path from a raw DataFrame to that
guarantee.

Real data may be messy: dates stored as strings; start dates appearing
after end dates; entity IDs that are missing; multiple descriptors for the
same real event (e.g. multiple BMIs in the same hospitalization); etc. The
cleaner's job is to handle that messiness explicitly, record every decision
it makes, make its process easily reportable, and hand off what is
structurally sound to the data object constructor.

The distinction between a cleaner and a data object is a distinction
between process and product. The cleaner is the process — configurable,
auditable, reproducible. The data object is the product — validated,
complete, ready for analysis.

---

## The pipeline

```
Raw DataFrame
    ↓
EpisodesCleaner / EventsCleaner /  — configured cleaning pipeline
AnalysisPeriodsCleaner                   records every rejected, changed,
    ↓                                    and merged row
Episodes / Events /                — validated, complete, ready
AnalysisPeriods
    ↓
EpisodesFilter / EventsFilter /    — optional subsetting
AnalysisPeriodFilter
    ↓
CohortTimeline / Analyzers
```

---

## Cleaners

`EventsCleaner` is a child of `Cleaner`. `EpisodesCleaner` and
`AnalysisPeriodsCleaner` are children of `IntervalsCleaner`, which is for
data with a start and an end, and is itself a child of `Cleaner`. The two
parents are never created directly.

### `EpisodesCleaner`

Cleans raw episode data and produces a validated `Episodes` object. Every
row that is rejected, changed, or merged is recorded with an explicit
reason.

```python
from eventus.cleaners import EpisodesCleaner, EpisodesCleanerConfig

config  = EpisodesCleanerConfig.build_from_yaml("episode_cleaner.yaml")
cleaner = EpisodesCleaner(raw_df, sem, config)
episodes  = cleaner.clean()
cleaner.print_report()
```

**Cleaning pipeline (in order)**

The names are the ones in the report.

| Step | Controlled by | Action |
|---|---|---|
| `missing_names` | `missing_names` | A missing value, written in any way → blank |
| `unreadable_numbers` | `numeric` columns in the semantics | Something that is not a number → blank. The row is kept |
| `missing_entity_ids` | always | No entity ID → rejected |
| `unreadable_dates` | `input_date_format` | A date that cannot be read → rejected |
| `finer_than_resolution` | `time_resolution` of the semantics | More detail than needed, such as a time when only the day counts → rounded down |
| `coarser_than_resolution` | `time_resolution` of the semantics | No time given when it was needed → midnight |
| `one_date_missing` | `coalesce_dates` | If True: fill in the start or the end from the other one. If False, there is no such step |
| `missing_dates` | always | Start or end still missing → rejected |
| `causality` | `causality_errors` | End before start. `"reject"`: rejected. `"swap"`: the two dates are swapped |
| `outside_date_limits` | `date_floor`, `date_ceiling` | A date outside the limits → rejected |
| `columns_not_in_semantics` | `drop_columns_not_in_semantics` | Columns that the semantics does not mention → dropped |
| `duplicates` | `drop_duplicate_rows` | The same as an earlier row in every column left → rejected |
| `close_in_time` | `merge_config` | Rows that overlap, or almost touch → merged into one |

**Results**

```python
cleaner.print_report()          # what each step did, in counts
cleaner.get_report()            # the same, as an EpisodesCleaningReport
cleaner.get_log()               # what happened to each row
cleaner.get_rejected_rows()     # the raw rows that were rejected, and why
cleaner.get_changed_rows()      # the raw rows that were changed, and why
```

Run `clean()` first; before that, they raise an error that says so. In the
last three, a row is called by its position in the raw data, starting at 0:
`original_row`.

Part of a printed report:

```
Episodes cleaning report: stay

raw data: 11 rows, 3 unique person

missing_entity_ids
  rejected: 1 row (9.1% of raw data)
    null_entity_id: 1
  left: 10 rows, 3 unique person

...

causality
  rule: causality_errors = reject
  rejected: 1 row (9.1% of raw data)
    end_before_start_rejected: 1
  left: 6 rows, 2 unique person

...

clean data: 3 rows (27.3% of raw data), 2 unique person
total: 8 rejected, 1 changed, 0 merged
```

The report can be saved: `cleaner.get_report().save_to_yaml("report.yaml")`.
See the [reports README](../reports/README.md).

**The date format**

`01/02/2022` can be January 2 or February 1, and the wrong
`input_date_format` reads it without any error. So the config, when
printed, and the report show how a date is read:

```
input_date_format   : '%m/%d/%Y'  (01/02/2022 is January 2, 2022)
```

**Missing values**

Raw data can write a missing value in many ways, such as `N/A` or `-99`.
List them in `missing_names`. Empty text is always missing.

In the clean data there is only one way: a blank, which pandas reads as
missing in any type of column (`NaN`, or `NaT` for dates). In text that
joins several values, a blank cannot be seen, so it is written as
`MISSING`: `flu | MISSING`.

**Numbers**

The semantics say which descriptor columns are `numeric`. In those, `20.5`
as text becomes a number, and what is not a number becomes a blank, which
the report counts as `unreadable_bmi`. Nothing is guessed: `1,200` can be
1200, or 1.2 in many countries, so it is not read.

**Columns that the semantics does not mention**

They are dropped, and the report lists them:

```
columns_not_in_semantics
  rule: drop_columns_not_in_semantics = True
  dropped: 2 columns
    insurer
    notes
  left: 95 rows, 19 patients
```

To keep a column, add it to `descriptor_cols` in the semantics. To keep them
all, set `drop_columns_not_in_semantics` to `False`. But then the rows cannot
be merged, since there is no rule for those columns, and the cleaner raises
an error that lists them.

This is done before looking for duplicates. Two falls on the same day that
differ only in `notes` are the same row once `notes` is dropped, so the
second is rejected as a duplicate.

**Numeric columns need a rule to be merged**

If the config says to merge, each `numeric` descriptor column needs a rule:
`mean`, `median`, `min`, or `max`. There is no default, since the right one
depends on the column: perhaps the mean of a BMI, but the maximum of a pain
score. The cleaner raises an error that lists the columns with no rule.

A category with no rule is a `sequence`, e.g. `flu | asthma`.

**What merging can hide**

Merging makes one row from several, so it can lose information without any
sign of it in the clean data. This is what happens, and where to see it:

- **A missing value.** Joined text says it: `flu | MISSING`. A number
  cannot: the median of 20, a missing value, and 30 is 25, like the median
  of 20 and 30. The report counts these: `incomplete: bmi in 1 merged row`.
- **How different the values were.** The mean of 24 and 26 is 25, and so is
  the mean of 15 and 35. To see the values, use the log or
  `keep_original_rows`.
- **The days in between.** With `meaningful_gap_days: 3`, a stay that ends
  on January 6 and one that starts on January 9 become one stay, and
  January 7 and 8 are now part of it. The report counts them as `adjacent`.
- **Which rows were merged.** The log has them, and `keep_original_rows`
  puts them in the clean data.

---

### `EpisodesCleanerConfig`

> *"I am a reproducible set of rules for what counts as a valid episode row. I can be built from a YAML file and saved back to one."*

All parameters have sensible defaults. Override via `build_from_yaml()`
to make cleaning choices explicit, versioned, and reproducible.

```python
config = EpisodesCleanerConfig.build_from_yaml("episode_cleaner.yaml")
config = EpisodesCleanerConfig()   # all defaults
config.save_to_yaml("episode_cleaner.yaml")
```

**Parameters**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `input_date_format` | str \| None | `None` | How the raw data writes its dates, e.g. `%m/%d/%Y`. If `None`, dates are written like `2022-01-31`, with or without a time |
| `missing_names` | list \| None | `None` | How the raw data writes a missing value, e.g. `["N/A", -99]`. They must match exactly, except for spaces around them |
| `coalesce_dates` | bool | `False` | Fill missing start from end (or vice versa) and record as changed |
| `causality_errors` | str | `"reject"` | `"reject"` or `"swap"` when end < start |
| `drop_columns_not_in_semantics` | bool | `True` | Drop the columns that the semantics does not mention. If `False` they are kept, but then the rows cannot be merged |
| `drop_duplicate_rows` | bool | `True` | Reject rows that repeat an earlier one in every column left |
| `merge_config` | IntervalsMergeConfig \| None | `None` | Merge overlapping or adjacent intervals using declared rules |
| `date_floor` | str | `"1920-01-01"` | Reject rows with a date before this one |
| `date_ceiling` | str | `"2100-01-01"` | Reject rows with a date after this one. Without a time, it includes the whole day |

**YAML example**

```yaml
input_date_format:   "%m/%d/%Y"
missing_names:       ["N/A", -99]
coalesce_dates:      false
causality_errors:    reject
drop_columns_not_in_semantics: true
drop_duplicate_rows: true
date_floor:          "1920-01-01"
date_ceiling:        "2100-01-01"

# Optional merge config:
# merge_config:
#   meaningful_gap_days: 1
#   descriptor_cols:
#     icd10_condition: unique
#     bmi_at_admission: median
#   keep_original_rows: true
```

With `keep_original_rows`, the clean data has one more column,
`original_rows`: the raw rows that went into each one, such as `0 | 2`.

---

### `EventsCleaner`

Cleans raw event data and produces a validated `Events`
object. Events are simpler than episodes — one date column, no
causality concept — so there are fewer steps.

```python
from eventus.cleaners import EventsCleaner, EventsCleanerConfig

config  = EventsCleanerConfig.build_from_yaml("evt_cleaner.yaml")
cleaner = EventsCleaner(raw_df, sem, config)
events  = cleaner.clean()
cleaner.print_report()
```

**Cleaning pipeline (in order)**

| Step | Controlled by | Action |
|---|---|---|
| `missing_names` | `missing_names` | A missing value, written in any way → blank |
| `unreadable_numbers` | `numeric` columns in the semantics | Something that is not a number → blank. The row is kept |
| `missing_entity_ids` | always | No entity ID → rejected |
| `unreadable_dates` | `input_date_format` | A date that cannot be read → rejected |
| `finer_than_resolution` | `time_resolution` of the semantics | More detail than needed → rounded down |
| `coarser_than_resolution` | `time_resolution` of the semantics | No time given when it was needed → midnight |
| `missing_dates` | always | No date → rejected |
| `outside_date_limits` | `date_floor`, `date_ceiling` | A date outside the limits → rejected |
| `columns_not_in_semantics` | `drop_columns_not_in_semantics` | Columns that the semantics does not mention → dropped |
| `duplicates` | `drop_duplicate_rows` | The same as an earlier row in every column left → rejected |
| `same_date` | `merge_config` | Events on the same date → merged into one |

The results are the same as for `EpisodesCleaner`: `print_report()`,
`get_report()`, `get_log()`, `get_rejected_rows()`, and
`get_changed_rows()`.

---

### `EventsCleanerConfig`

> *"I am a reproducible set of rules for what counts as a valid event row. I can be built from a YAML file and saved back to one."*

```python
config = EventsCleanerConfig.build_from_yaml("evt_cleaner.yaml")
config = EventsCleanerConfig()   # all defaults
config.save_to_yaml("evt_cleaner.yaml")
```

**Parameters**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `input_date_format` | str \| None | `None` | How the raw data writes its dates, e.g. `%m/%d/%Y`. If `None`, dates are written like `2022-01-31`, with or without a time |
| `missing_names` | list \| None | `None` | How the raw data writes a missing value, e.g. `["N/A", -99]`. They must match exactly, except for spaces around them |
| `drop_columns_not_in_semantics` | bool | `True` | Drop the columns that the semantics does not mention. If `False` they are kept, but then the rows cannot be merged |
| `drop_duplicate_rows` | bool | `True` | Reject rows that repeat an earlier one in every column left |
| `merge_config` | EventsMergeConfig \| None | `None` | Merge events on the same date using declared rules |
| `date_floor` | str | `"1920-01-01"` | Reject rows with date before this value |
| `date_ceiling` | str | `"2100-01-01"` | Reject rows with date after this value. Without a time, it includes the whole day |

**YAML example**

```yaml
input_date_format:   "%m/%d/%Y"
missing_names:       ["N/A", -99]
drop_columns_not_in_semantics: true
drop_duplicate_rows: true
date_floor:          "1920-01-01"
date_ceiling:        "2100-01-01"

# Optional merge config:
# merge_config:
#   descriptor_cols:
#     triage_level: unique
#   keep_original_rows: true
```

---

### `AnalysisPeriodsCleaner`

Cleans raw analysis periods and produces a validated `AnalysisPeriods`
object, with one period per entity. It is for periods that are already in
the data, such as the dates of insurance coverage. To build them from
dates, ages, events, or episodes, use the `construct_from_` methods of
`AnalysisPeriods`.

```python
from eventus.cleaners import (
    AnalysisPeriodsCleaner, AnalysisPeriodsCleanerConfig
)

config  = AnalysisPeriodsCleanerConfig(several_periods="longest")
cleaner = AnalysisPeriodsCleaner(raw_df, sem, config)
periods = cleaner.clean()
cleaner.print_report()
```

The steps are those of `EpisodesCleaner`, without `unreadable_numbers`, and
one more at the end:

| Step | Controlled by | Action |
|---|---|---|
| `one_period_per_entity` | `several_periods` | An entity still has more than one period → rejected, or merged into one |

The results are the same as for `EpisodesCleaner`. However, if no periods
are left, `clean()` raises an error, since there are no `AnalysisPeriods`
without at least one entity. The report is there to see why.

---

### `AnalysisPeriodsCleanerConfig`

It has the parameters of `EpisodesCleanerConfig`, and one more:

| Parameter | Type | Default | Description |
|---|---|---|---|
| `several_periods` | str | `"reject"` | What to do with an entity that, after all the other steps, still has more than one period |

For example, a patient was covered from January to March, and from June to
December:

| `several_periods` | What is left |
|---|---|
| `"reject"` | Nothing. The patient is lost |
| `"first"` | January to March |
| `"last"` | June to December |
| `"longest"` | June to December. If two are as long, the first of them |
| `"first_to_last"` | January to December |

**Be careful with `"first_to_last"`.** April and May now count, even if there
is no data for them. An ED visit in May would not be there, and it looks as
if there was none.

---

## Filters

Filters subset validated data objects. They are chainable — each method
returns a new filter wrapping the result, so calls compose naturally.
The original object is never mutated. Call `.result` to retrieve the
final filtered object.

```python
from eventus.cleaners import EpisodesFilter
from eventus.types import DateBoundary

filtered = (
    EpisodesFilter(episodes)
    .by_entities(my_entity_ids)
    .by_dates(start="2022-01-01", end="2022-12-31")
    .result
)
```

### `DateBoundary`

Controls whether a date boundary is inclusive or exclusive. Imported
from `eventus.types`.

```python
from eventus.types import DateBoundary

DateBoundary.INCLUSIVE   # >= or <=
DateBoundary.EXCLUSIVE   # >  or <
```

All filter `by_dates()` and `to_obs_period()` methods accept
`start_bound` and `end_bound` parameters of type `DateBoundary`.
Default is `DateBoundary.INCLUSIVE` for both.

---

### `EpisodesFilter`

```python
from eventus.cleaners import EpisodesFilter

EpisodesFilter(episodes).by_entities(entity_ids).result         # → Episodes
EpisodesFilter(episodes).by_dates(start, end).result            # → Episodes
EpisodesFilter(episodes).to_obs_period(obs, clip=True).result   # → Episodes
```

**Methods**

`by_entities(entity_ids)` — keep only episodes belonging to the
specified entities.

`by_dates(start, end, start_bound, end_bound)` — keep only episodes
whose start is within the start bound and end is within the end bound.
At least one of `start` or `end` must be provided.

`to_obs_period(obs_period, clip, start_bound, end_bound)` — filter
episodes to each entity's observation window. Only entities present in
`obs_period` are kept. The `clip` parameter controls what happens to
episodes that partially overlap the window:
- `clip=True` (default) — episodes are clipped to the obs boundary
- `clip=False` — episodes that partially overlap are dropped entirely

---

### `EventsFilter`

```python
from eventus.cleaners import EventsFilter

EventsFilter(occs).by_entities(entity_ids).result          # → Events
EventsFilter(occs).by_dates(start, end).result             # → Events
EventsFilter(occs).to_obs_period(obs).result               # → Events
```

Events are point-in-time — there is no clipping. An event
either falls inside the observation window or it does not.

---

### `AnalysisPeriodFilter`

```python
from eventus.cleaners import AnalysisPeriodFilter

AnalysisPeriodFilter(obs).by_entities(entity_ids).result        # → AnalysisPeriods
AnalysisPeriodFilter(obs).by_dates(start, end).result           # → AnalysisPeriods
```

`AnalysisPeriods` defines one observation window per entity — it
*is* the time window. Filtering by date keeps only entities whose
entire observation window falls within the given range. It does not
clip the windows themselves. To clip episodes to obs windows, use
`EpisodesFilter.to_obs_period()`.

The `how_built` property on the filtered result is updated to
record that a filter was applied.

---

## Design notes

**Config is the methods section.** Every analytical and cleaning
decision lives in a versioned YAML file, not in code. A config can be
built from YAML, inspected, modified, and saved back to YAML. The
config file is the record of what was done — reproducible and auditable
by design.

**Rejected and changed rows are first-class outputs.** A cleaner that only
tells you how many rows it dropped is not auditable. The cleaners record
every row that was rejected, changed, or merged, with an explicit reason.
These are accessible as DataFrames and can be inspected, saved, or
reported on.

**Filters are chainable and non-mutating.** Each filter call returns a
new filter wrapping the result. The original object is never changed.
This makes filter pipelines explicit and composable without side
effects.

**The cleaner and the data object enforce the same rules, at different
stages.** The cleaner handles the messy reality of raw data — it
repairs what can be repaired and rejects what cannot. The data object
enforces that what it receives is already sound. The two layers are
complementary, not redundant.
