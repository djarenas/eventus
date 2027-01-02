# eventus.reports

What a cleaner did, step by step, and why.

---

## Why reports exist

Cleaning decides what records go into a study. The pipeline should not only
be easily configurable but it should be easily read and/or visualized so that
an analysis can be easily understood.

A report records each decision: which
rule was used, how many rows and entities it affected, and what is left.
It can be printed, or saved next to the results.

A report holds counts, not data, so it can be shared when the data cannot.

---

## Classes

A report is a list of steps, in order. Each step starts with the rows and
entities that the last one ended with; if they do not connect, the report
cannot be created.

### Cleaning steps

There is one class for each thing that a step can do. All five are children
of `CleaningStep`, which is never created directly.

| | `RejectionStep` | `FilterStep` | `MergeStep` | `ChangeStep` | `DropColumnsStep` |
|---|---|---|---|---|---|
| What it did | removed rows | left rows out | combined rows into others | changed values | dropped columns |
| Can lose rows | yes | yes | yes | no | no |
| Can lose entities | yes | yes | no | no | no |
| Reasons per row | one or more | exactly one | exactly one | one or more | none |

Both `RejectionStep` and `FilterStep` are about rows that are gone. A rejected
row has something wrong with it, such as a missing date. A row that was left
out by a filter has nothing wrong with it; it is just not part of the study.
They are two steps so that a paper can report them separately.

A name that starts with `n_` is a number, such as `n_rows_out`. The
`reasons` are a dictionary with the number of rows for each reason. When a
rejected or changed row has two reasons, it counts under each.

`MergeStep` also has `reasons_by_column`: for each `also_defined_by`
column, and each of its values, the merged rows per reason. Each column is
counted on its own. Combinations of columns could be added in a later
version if there is demand for them.

And it has `incomplete_by_column`: for each column, the merged rows where
some of the values were missing. A number that was combined without them
looks like any other, so this is the only place that says it.

`DropColumnsStep` has `columns_dropped`: the names of the columns.

```python
MergeStep(
    name="close_in_time",
    n_rows_in=1_000,
    n_rows_out=975,
    n_entities_in=305,
    n_entities_out=305,
    reasons={"overlapping": 16, "adjacent": 6, "same_day": 3},
    reasons_by_column={
        "hospital_id": {
            "A": {"overlapping": 12, "adjacent": 5, "same_day": 3},
            "B": {"overlapping": 4, "adjacent": 1},
        },
    },
    settings={"meaningful_gap_days": 3},
)
```

### Cleaning reports

`EventsCleaningReport` is a child of `CleaningReport`.
`EpisodesCleaningReport` and `AnalysisPeriodsCleaningReport` are children of
`IntervalsCleaningReport`, which is for data with a start and an end, and is
itself a child of `CleaningReport`. The two parents are never created
directly.

| | `EpisodesCleaningReport` | `EventsCleaningReport` | `AnalysisPeriodsCleaningReport` |
|---|---|---|---|
| `semantics` | `EpisodeSemantics` | `EventSemantics` | `AnalysisPeriodSemantics` |
| `config` | `EpisodesCleanerConfig` | `EventsCleanerConfig` | `AnalysisPeriodsCleanerConfig` |
| `steps` | those of any data, and those of intervals | those of any data, and `same_date` | those of any data, those of intervals, and `one_period_per_entity` |
| `eventus_version` | this one, by default | this one, by default | this one, by default |

A report only accepts the steps that can happen to its kind of data:

- Any data: `missing_names`, `unreadable_numbers`, `missing_entity_ids`,
  `unreadable_dates`, `finer_than_resolution`, `coarser_than_resolution`,
  `missing_dates`, `outside_date_limits`, `columns_not_in_semantics`, and
  `duplicates`.
- Intervals: also `one_date_missing`, `causality`, and `close_in_time`.
- Events: also `same_date`.
- Analysis periods: those of intervals, and `one_period_per_entity`.

```python
from eventus.reports import EpisodesCleaningReport, MergeStep, RejectionStep

report = EpisodesCleaningReport(
    semantics=semantics,
    config=config,
    steps=[
        RejectionStep(
            name="missing_dates",
            n_rows_in=100,
            n_rows_out=95,
            n_entities_in=20,
            n_entities_out=19,
            reasons={"null_start_date": 5},
        ),
        MergeStep(
            name="close_in_time",
            n_rows_in=95,
            n_rows_out=80,
            n_entities_in=19,
            n_entities_out=19,
            reasons={"overlapping": 9, "same_day": 6},
            settings={"meaningful_gap_days": 1},
        ),
    ],
)
report.print_report()
report.save_to_yaml("cleaning_report.yaml")
```

```
Episodes cleaning report: hospital_stay

raw data: 100 rows, 20 patients

missing_dates
  rejected: 5 rows (5.0% of raw data)
    null_start_date: 5
  left: 95 rows, 19 patients

close_in_time
  rule: meaningful_gap_days = 1
  merged: 15 rows (15.0% of raw data)
    overlapping: 9
    same_day: 6
  left: 80 rows, 19 patients

clean data: 80 rows (80.0% of raw data), 19 patients
total: 5 rejected, 0 changed, 15 merged
```

The entities are called by the `entity_name` of the semantics.

The printout is a summary, and says so whenever something is cut short. The
saved YAML has everything:

- Only the 5 reasons with the most rows are printed.
- For `reasons_by_column`, only the number of values is printed.
- A step that found nothing says `none found`, under its rules if it has any.

**Before you share a saved report,** look for small counts in
`reasons_by_column`. A hospital with a single merge could point to a person.

The saved YAML includes the whole config, so the same cleaning can be run
again.

The cleaners make these reports: `cleaner.get_report()`.
