# eventus.reports

What a cleaner did, step by step, and why.

---

## Why reports exist

Cleaning decides who is in a study. A report records each decision: which
rule was used, how many rows and entities it affected, and what is left.
It can be printed, or saved next to the results.

A report holds counts, not data, so it can be shared when the data cannot.

---

## Classes

A report is a list of steps, in order. Each step starts with the rows and
entities that the last one ended with; if they do not connect, the report
cannot be created.

### Cleaning steps

There is one class for each thing that can happen to the rows. All three
are children of `CleaningStep`, which is never created directly.

| | `RejectionStep` | `MergeStep` | `ChangeStep` |
|---|---|---|---|
| What it did | removed rows | combined rows into others | changed values |
| Can lose rows | yes | yes | no |
| Can lose entities | yes | no | no |
| Needs reasons | yes | optional | yes |

A row counts under each reason it has, so the reasons can add up to more
than the rows.

### Cleaning reports

Both are children of `CleaningReport`, which is never created directly.

| | `EpisodesCleaningReport` | `EventsCleaningReport` |
|---|---|---|
| `semantics` | `EpisodeSemantics` | `EventSemantics` |
| `config` | `EpisodesCleanerConfig` | `EventsCleanerConfig` |
| `steps` | any cleaning steps | any cleaning steps |
| `eventus_version` | this one, by default | this one, by default |

```python
from eventus.reports import EpisodesCleaningReport, MergeStep, RejectionStep

report = EpisodesCleaningReport(
    semantics=semantics,
    config=config,
    steps=[
        RejectionStep(
            name="start_and_end",
            rows_in=100,
            rows_out=95,
            entities_in=20,
            entities_out=19,
            reasons={"null_start_date": 5},
        ),
        MergeStep(
            name="merge",
            rows_in=95,
            rows_out=80,
            entities_in=19,
            entities_out=19,
        ),
    ],
)
report.print_report()
report.save_to_yaml("cleaning_report.yaml")
```

```
Episodes cleaning report: hospital_stay
                           rows          patients
In                          100                20
  start_and_end  rejected    -5    5.0%        -1
    null_start_date: 5
  merge          merged     -15   15.0%
Out                          80   80.0%        19

Rejected 5, merged 15, changed 0
```

The entities are counted under the `entity_name` of the semantics.

The saved YAML includes the whole config, so the same cleaning can be run
again.

The cleaners do not use these reports yet.
