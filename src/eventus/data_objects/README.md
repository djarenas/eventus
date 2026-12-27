# eventus.data_objects

Validated, self-describing containers for longitudinal data. A data
object that exists is guaranteed to be structurally sound — constructors
raise on invalid inputs, so nothing downstream needs to check.

Row-level cleaning is the responsibility of the cleaners module. Data
objects are the product of that process, not the process itself.

---

## Why data objects exist

A pandas DataFrame does not know what its columns mean or whether its
data is clean. An eventus data object knows both. It holds a DataFrame
as an attribute — not the other way around — and carries the semantics
object that declares what every column means.

The guarantee is binary: either a data object exists and is complete,
or it does not exist at all. There are no partial objects and no silent
failures. A function that receives an `Episodes` object can trust that
every row has a valid entity identifier, a start date, and an end date,
and that start precedes or equals end. That trust was earned at
construction and does not need to be re-earned downstream.

---

## Class hierarchy

`DatedRecords` holds what all data objects have in common. `Intervals`
holds what everything with a start and an end has in common: the checks of
the two dates. Neither is ever created directly.

```
DatedRecords
├── Events                one date
└── Intervals             a start and an end
    ├── Episodes
    └── AnalysisPeriods   one row per entity
```

---

## Dates

Text dates must be written to match the `time_resolution` of the
semantics, or finer:

| `time_resolution` | Written like |
|---|---|
| `day` (default) | `2022-01-31` |
| `hour` | `2022-01-31 10:00` |
| `minute` | `2022-01-31 10:45` |
| `second` | `2022-01-31 10:45:30` |

Finer times are rounded down, with a warning. Other formats, numbers, and
time zones raise an error. Columns that already hold real dates are
accepted.

---

## Classes

### `Episodes`

A validated container for interval episode data. Every row has a valid
entity identifier, a start date, and an end date. Causality is
enforced — start must precede or equal end.

```python
from eventus.data_objects import Episodes

episodes = Episodes(df, sem)
```

The constructor validates in order: DataFrame, semantics type, required
columns present, dates in the right format, no nulls in entity/start/end,
causality.
Any violation raises immediately with a specific message pointing to
`EpisodesCleaner` for resolution.

**Attributes**

| Attribute | Type | Description |
|---|---|---|
| `data` | `pd.DataFrame` | Validated episode rows, index reset |
| `semantics` | `EpisodeSemantics` | Column mappings and identity label |

**Construction from clean data**

The normal path is through `EpisodesCleaner`, which handles messy raw
data and hands off only what is structurally sound:

```python
from eventus.cleaners import EpisodesCleaner, EpisodesCleanerConfig

config   = EpisodesCleanerConfig.build_from_yaml("cleaner.yaml")
episodes = EpisodesCleaner(raw_df, sem, config).clean()
```

Direct construction is available when data is already clean:

```python
episodes = Episodes(clean_df, sem)
```

**Construction from events**

An event plus a length is an episode. The offsets work as in
`AnalysisPeriods.construct_from_events()`:

```python
# Each prescription lasts 30 days
episodes = Episodes.construct_from_events(prescriptions, 0, 30)
```

The new columns are `episode_start` and `episode_end`. The defining,
descriptor, and ID columns are kept.

---

### `Events`

A validated collection of point-in-time events. Each row has a valid
entity identifier and a date. Unlike `Episodes`, there is no end date —
events are instantaneous. No causality check, no overlap merging.

```python
from eventus.data_objects import Events

events = Events(df, sem)
```

The constructor validates in order: DataFrame, semantics type, required
columns present, dates in the right format, no nulls in entity/date.

**Attributes**

| Attribute | Type | Description |
|---|---|---|
| `data` | `pd.DataFrame` | Validated event rows, index reset |
| `semantics` | `EventSemantics` | Column mappings and identity label |

```python
from eventus.cleaners import EventsCleaner, EventsCleanerConfig

config = EventsCleanerConfig.build_from_yaml("cleaner.yaml")
events = EventsCleaner(raw_df, sem, config).clean()
```

**Construction from episodes**

The start or the end of an episode is an event:

```python
admissions = Events.construct_from_episodes(stays, which="start")
discharges = Events.construct_from_episodes(stays, which="end")
```

The new column is `event_date`. The defining, descriptor, and ID columns
are kept.

---

### `AnalysisPeriods`

The period in which each entity is analyzed. There is one row per entity,
and each can have its own dates.

```python
from eventus.data_objects import AnalysisPeriods

periods = AnalysisPeriods(df, sem)
```

The constructor validates in order: DataFrame, semantics type, required
columns present, dates in the right format, no nulls in entity/start/end,
causality, one row per entity, at least one entity.

**Attributes and properties**

| Name | Type | Description |
|---|---|---|
| `data` | `pd.DataFrame` | One row per entity, index reset |
| `semantics` | `AnalysisPeriodSemantics` | Column mappings and identity label |
| `identity` | `str` | Name of these periods, from the semantics. Default `"general_entity"` |
| `how_built` | `str` | How this object was built, written by the object itself |
| `description` | `str \| None` | Why these periods, in your own words |

**Built from other objects**

There are four ways to build one. In all of them the columns are
`analysis_start` and `analysis_end`.

| From | Method | `how_built` |
|---|---|---|
| a calendar | `construct_from_calendar()` | `2022-01-01 to 2022-12-31, same for everyone` |
| ages | `construct_from_age_window()` | `ages 18 to 25 years` |
| `Events` | `construct_from_events()` | `365 days before to 365 days after 'diagnosis'` |
| `Episodes` | `construct_from_episodes()` | `first start to last end of 'hospital_stay'` |

**From a calendar** — the same dates for every entity:

```python
periods = AnalysisPeriods.construct_from_calendar(
    entity_ids = episodes.data["patient_id"].unique(),
    start      = "2022-01-01",
    end        = "2022-12-31",
    entity_col = "patient_id",
    identity   = "medicaid_2022",
)
```

**From events** — around the event of each entity, which must have only
one. Negative offsets are before the event. The unit is `"days"` (default),
`"months"`, or `"years"`:

```python
# A year before to a year after each diagnosis
periods = AnalysisPeriods.construct_from_events(
    diagnoses, offset_start=-365, offset_end=365
)
```

**From an age window** — a birth is an event, so this is
`construct_from_events()` on births. The age unit is `"years"` (default) or
`"months"`. When a birthday does not exist, such as February 29 in most
years, the last day of the month is used, with a warning:

```python
periods = AnalysisPeriods.construct_from_age_window(
    entity_df  = demographics_df,
    dob_col    = "date_of_birth",
    age_start  = 18,
    age_end    = 25,
    entity_col = "patient_id",
    identity   = "age_18_to_25",
)
```

**From episodes** — from the first start to the last end of each entity:

```python
periods = AnalysisPeriods.construct_from_episodes(episodes)
```

---

## Shared behavior

**`copy()`** — all data object classes implement `copy()`, returning a
new instance of the same type wrapping a copy of the data. The `how_built`
and `description` of `AnalysisPeriods` are preserved through copy.

**`__len__()`** — returns the number of rows in `.data`.

**`__repr__()`** — all classes print a structured summary. For
`AnalysisPeriods` this includes `identity`, `how_built`, column names,
entity count, and period length statistics.

---

## Design note

Data objects enforce their own validity at construction. This means a
valid object is a guarantee rather than a hope. The cost of establishing
that guarantee is paid once — at the boundary where raw data becomes a
data object — and everything downstream inherits it for free.

This is why data objects do not accept raw DataFrames from arbitrary
sources and silently ignore problems. The constructor is the gate. Once
you are past it, you are on solid ground.
