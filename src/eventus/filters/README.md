# eventus.filters

Keep a part of a data object: some entities, some dates, or what is inside
the analysis period of each entity.

---

## How a filter works

A filter is given one data object. Each type of filter is a method, and
returns a new data object. The one that it was given never changes.

```python
from eventus import EpisodesFilter

stays_2022 = EpisodesFilter(stays).keep_dates(
    start="2022-01-01", end="2022-12-31"
)
```

To use two filters, give the result of the first one to the second:

```python
some_stays = EpisodesFilter(stays_2022).keep_entities([1, 2, 3])
```

---

## A filter is an operation on objects

In `eventus`, objects are combined to make other objects. A filter is one of
these operations:

```
Events   + AnalysisPeriods  →  Events     (EventsFilter)
Episodes + AnalysisPeriods  →  Episodes   (EpisodesFilter)
```

What comes out is the same type of object as what went in, so it can be used
in the next operation.

---

## Types of filter

| | `EventsFilter` | `EpisodesFilter` | `AnalysisPeriodsFilter` |
|---|---|---|---|
| `keep_entities(entity_ids)` | yes | yes | yes |
| `keep_dates(start, end)` | yes | yes | yes |
| `keep_inside_periods(periods)` | yes | yes, with `clip` | no |

The first and the last day are always kept.

**`keep_dates`** needs a start, an end, or both. Episodes and analysis
periods are kept only if all of their days are between the two dates. They
are never cut.

**`keep_inside_periods`** uses the analysis period of each entity. If an
entity has no period, nothing of it is kept. An episode can be only partly
inside. For example, a stay from December 30 to January 5, when the period
starts on January 1:

| | Result |
|---|---|
| `clip=True` (default) | it is cut, and is now from January 1 to January 5 |
| `clip=False` | it is not kept |

---

## Classes

```
Filter
├── EventsFilter
└── IntervalsFilter
    ├── EpisodesFilter
    └── AnalysisPeriodsFilter
```

`Filter` and `IntervalsFilter` are never created directly.

The children do not add much to their parents yet. They are separate this
early on purpose: as we think of more filters, some will make sense for only
one type of data. For example, keeping the episodes that last at least three
days makes no sense for events, which have only one date. A filter like that
is one new method in `EpisodesFilter`, and nothing else has to change. A
filter that makes sense for all of them goes in `Filter`.
