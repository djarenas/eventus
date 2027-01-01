# Chapter 1 — The Data Problem

## Vignette: Cleaning Hospitalization Claims

You are a clinical researcher studying the relationship between
hospitalizations and subsequent emergency department visits in a
Medicaid population. Your institution's data warehouse gives you a
hospitalization file; but it has one row per claim, not one row per
hospitalization.

Before you can ask any scientific question, you need to answer a more
mundane one: *"Do I know how many times each patient was hospitalized?"*
This sounds simple. It is not.

Your file has 11,500 rows and 800 unique patients.

---

### The six problems

**Problem 1 — Duplicate claims.** A single 5-day hospitalization
generates multiple rows — one per billing day, one per diagnosis code,
one per provider. You have 11,500 rows but far fewer actual visits.

**Problem 2 — Overlapping stays.** A patient transferred between units
generates two overlapping intervals. Counting rows overestimates their
hospitalization burden.

**Problem 3 — Missing dates and identifiers.** 3% of rows have a null
admit date. Another 1% have a null patient ID. These need to be removed
— and your IRB report will ask how many and why.

**Problem 4 — Implausible dates.** System errors produce admit dates in
1899 or 2090. A script that silently keeps these corrupts every
downstream analysis.

**Problem 5 — Same-day readmissions vs. continuous stays.** A patient
discharged Monday and readmitted Tuesday — one stay or two? The answer
depends on your research question and must be a deliberate, documented
choice.

**Problem 6 — Overlapping stays at different hospitals are not the same
episode.** Patient P0023 has two overlapping records — one at Hospital A,
one at Hospital B. That is a transfer, not a duplicate. A cleaner that
merges all overlapping intervals regardless of hospital just destroyed
a clinically meaningful distinction. The hospital is part of what
defines a hospitalization episode.

---

> ### The script-based alternative
>
> To make the comparison concrete, we asked a large language model to
> implement the same cleaning pipeline using standard pandas — then
> refactored the result to use global constants, making it as clean and
> fair as possible. The script produces correct output.
> The script is at
> `vignettes/without_eventus/without_eventus_clean_hospitalizations.py`.
>
> | Feature | Without eventus | With eventus | Notes |
> |---|:---:|:---:|---|
> | Cleans the data | ✓ | ✓ | 117 lines vs 14 lines (8×) |
> | Per-row rejection tracking | ✓ | ✓ | Coded manually vs included at no cost |
> | Config is versioned | ✗ | ✓ | YAML file — the record of every decision |
> | Reusable on new dataset | ✗ | ✓ | Change semantics YAML — one place |
> | IRB-ready report | ✗ | ✓ | `cleaner.print_report()` — automatic |
> | Column names decoupled | ✗ | ✓ | Semantics YAML defined once, never referenced again |
> | Transfer-aware merging | ✓ | ✓ | Hardcoded groupby vs `also_defined_by` in semantics |
> | Adding a new grouping column | ✗ | ✓ | Rewrite the merge loop vs one line in semantics YAML |
> | Adding a new descriptor | ✗ | ✓ | Hardcoded logic in loop vs one line in cleaner YAML |
>
> **The structural problem is not the code quality — it is the
> paradigm.**

---

## The eventus solution

### Step 1 — Declare what the data means

The first step is not cleaning — it is declaring what your columns mean
and what defines a hospitalization episode. This lives in a YAML file.

```yaml
# configs/hospitalization_semantics.yaml

identity:        inpatient_hospitalization
entity_id_col:   patient_id
start_time_col:  admit_date
end_time_col:    discharge_date
also_defined_by:
  - hospital_id
descriptor_cols:
  icd10_condition:
    type: category
```

`also_defined_by: [hospital_id]` says: *"A hospitalization IS defined
by its hospital. Two overlapping records at different hospitals are a
transfer — different episodes. Two overlapping records at the same
hospital are the same episode recorded twice."*

```python
import eventus
import pandas as pd

raw_hosp_df = pd.read_csv("vignettes/data/ch01_hospitalization_claims.csv")

sem = eventus.EpisodeSemantics.build_from_yaml("configs/hospitalization_semantics.yaml")
```

### Step 2 — Configure the cleaner

Every cleaning decision lives in a versioned YAML file.

```yaml
# configs/hospitalization_cleaner.yaml

coalesce_dates:      false
causality_errors:    reject
drop_duplicate_rows: true
date_floor:          "1920-01-01"
date_ceiling:        "2030-01-01"

merge_config:
  meaningful_gap_days: 1
  descriptor_cols:
    icd10_condition: unique
```

`meaningful_gap_days: 1` is the answer to Problem 5. `also_defined_by`
in semantics is the answer to Problem 6. Both are explicit, versioned,
and documented.

### Step 3 — Clean

```python
config  = eventus.EpisodesCleanerConfig.build_from_yaml("configs/hospitalization_cleaner.yaml")
cleaner = eventus.EpisodesCleaner(raw_hosp_df, sem, config)
episodes  = cleaner.clean()
cleaner.print_report()
```

```
Episodes cleaning report: inpatient_hospitalization

raw data: 11,500 rows, 795 unique patient_id

...

missing_entity_ids
  rejected: 115 rows (1.0% of raw data)
    null_entity_id: 115
  left: 11,385 rows, 795 unique patient_id

...

missing_dates
  rejected: 341 rows (3.0% of raw data)
    null_start_date: 341
  left: 11,044 rows, 793 unique patient_id

causality
  rule: causality_errors = reject
  rejected: 54 rows (0.5% of raw data)
    end_before_start_rejected: 54
  left: 10,990 rows, 793 unique patient_id

outside_date_limits
  rule: date_floor = 1920-01-01
  rule: date_ceiling = 2030-01-01
  rejected: 2 rows (<0.1% of raw data)
    before_date_floor: 1
    after_date_ceiling: 1
  left: 10,988 rows, 793 unique patient_id

...

duplicates
  rule: drop_duplicate_rows = True
  rejected: 8,624 rows (75.0% of raw data)
    duplicate_row: 8,624
  left: 2,364 rows, 793 unique patient_id

close_in_time
  rule: meaningful_gap_days = 1
  merged: 67 rows (0.6% of raw data)
    overlapping: 65
    same_day: 2
  incomplete: icd10_condition in 4 merged rows
  by hospital_id: 3 values, see the YAML
  left: 2,297 rows, 793 unique patient_id

clean data: 2,297 rows (20.0% of raw data), 793 unique patient_id
total: 9,136 rejected, 0 changed, 67 merged
```

Every rejected row is accounted for with an explicit reason.
To inspect them directly:

```python
cleaner.get_rejected_rows()   # → pd.DataFrame, one row per rejected input row
```

### Step 4 — Inspect the result

```python
print(episodes)
```

```
Episodes(
  rows             : 2,297
  unique entities  : 793
  entity_col       : 'patient_id'
  start_col        : 'admit_date'
  end_col          : 'discharge_date'
)
```

The `Episodes` object is validated and structurally sound. Transfers
are preserved — overlapping stays at different hospitals were never
merged. Same-hospital overlaps within a 1-day gap were merged into
single episodes. `icd10_condition` values were aggregated as unique
pipe-delimited strings across merged rows.

7 of the 800 patients had all their records rejected — null patient IDs
account for the difference between 800 input patients and 793 in the
clean result.

---

## What this demonstrated

- **Domain agnosticism** — column names defined once in
  `EpisodeSemantics`, never referenced again.

- **Config is the methods section** — every cleaning decision in a
  versioned YAML file. The file is the reproducible record of what
  was done.

- **Auditable by design** — the rejection report is automatic. No
  manual bookkeeping. No silent failures.

- **`also_defined_by` makes merging clinically honest** — two
  overlapping records at different hospitals are a transfer, not a
  duplicate. This distinction is declared once in semantics and
  respected by the cleaner automatically.

- **14 lines of analysis code vs 117 lines without eventus** (8×) —
  and the 117 lines produce correct output but cannot provide a versioned
  record of cleaning decisions, a structured per-row audit trail, or
  extensibility without rewriting the merge loop. The gap is not
  correctness — it is transparency, auditability, and reproducibility
  as structural properties of the pipeline.

---

*The next chapter examines descriptor aggregation — how numeric
and categorical metadata are handled when episodes are merged.*

---

## Bonus A — Cleaning Event Data

ED visit data is simpler than hospitalization data — a patient, a date,
no duration. But the same design decisions apply. An ED visit is also
defined by its hospital — a patient who visits Hospital A and Hospital B
on the same day had two visits, not one.

### The semantics

```yaml
# configs/ed_semantics.yaml

identity:        ed_visit
entity_id_col:   patient_id
date_col:        ed_visit_date
also_defined_by:
  - hospital_id
descriptor_cols:
  icd10_condition:
    type: category
  systolic_bp:
    type: numeric
```

### The code

```python
raw_ed_df = pd.read_csv("vignettes/data/ch01_06_ed_visits.csv")

sem       = eventus.EventSemantics.build_from_yaml("configs/ed_semantics.yaml")
config    = eventus.EventsCleanerConfig.build_from_yaml("configs/ed_cleaner.yaml")
cleaner   = eventus.EventsCleaner(raw_ed_df, sem, config)
ed_visits = cleaner.clean()
cleaner.print_report()
print(ed_visits)
```

```
Events cleaning report: ed_visit

raw data: 5,459 rows, 724 unique patient_id

...

missing_entity_ids
  rejected: 54 rows (1.0% of raw data)
    null_entity_id: 54
  left: 5,405 rows, 724 unique patient_id

...

missing_dates
  rejected: 108 rows (2.0% of raw data)
    null_date: 108
  left: 5,297 rows, 723 unique patient_id

...

duplicates
  rule: drop_duplicate_rows = True
  rejected: 1,907 rows (34.9% of raw data)
    duplicate_row: 1,907
  left: 3,390 rows, 723 unique patient_id

clean data: 3,390 rows (62.1% of raw data), 723 unique patient_id
total: 2,069 rejected, 0 changed, 0 merged
```

```
Events(
  identity        : 'ed_visit'
  rows            : 3,390
  unique entities : 723
  entity_col      : 'patient_id'
  date_col        : 'ed_visit_date'
)
```

77 of the 800 patients had all their ED visit records rejected —
primarily null patient IDs and null dates — accounting for the
difference between 800 input patients and 723 in the clean result.

The without-eventus equivalent is at
`vignettes/without_eventus/without_eventus_clean_ed_visits.py`.
