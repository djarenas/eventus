"""
contracts.py
Relevant to every part of eventus
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# --------- TIME ---------------------------------------------------
"""
Everything in a data object is written with the same date format. It keeps
this information so that every object that consumes it knows how the time
data is written. There are various options for date_format and they are set
by the time_resolution chosen in semantics.
"""
DATE_FORMATS: dict[str, str] = {
    "day":    "%Y-%m-%d",
    "hour":   "%Y-%m-%d %H:00",
    "minute": "%Y-%m-%d %H:%M",
    "second": "%Y-%m-%d %H:%M:%S",
}

# --------- MISSING DATA -------------------------------------------
"""
What a missing value is in clean data, for each type of column. pandas reads
all of them as missing: isna() finds them, and averages skip them.
To ask if something is missing, use find_missing() in missing_utils.py.
"""
MISSING_VALUES: dict[str, object] = {
    "text":   np.nan,
    "number": np.nan,
    "date":   pd.NaT,
}

"""
Text that joins several values cannot have a blank inside, so it has this
word. For example, 'flu | MISSING'.
"""
MISSING_IN_JOINED_TEXT: str = "MISSING"

# --------- CLEANING PIPELINE --------------------------------------

"""
eventus abstracts cleaning steps so that they are easy to print and
visualize in pipeline graphs. These lists say which names are allowed (the
order here does not matter).
"""
CLEANING_STEPS: tuple[str, ...] = (
    "missing_names",
    "unreadable_numbers",
    "missing_entity_ids",
    "unreadable_dates",
    "finer_than_resolution",
    "coarser_than_resolution",
    "missing_dates",
    "outside_date_limits",
    "columns_not_in_semantics",
    "duplicates",
)

"""
cleaning steps that are specific to intervals data objects (those with a
start and an end)
"""
INTERVALS_CLEANING_STEPS: tuple[str, ...] = (
    *CLEANING_STEPS,
    "one_date_missing",
    "causality",
    "close_in_time",
)

"""
cleaning steps that are specific to AnalysisPeriods
"""
ANALYSIS_PERIODS_CLEANING_STEPS: tuple[str, ...] = (
    *INTERVALS_CLEANING_STEPS,
    "one_period_per_entity",
)

"""
cleaning steps that are specific to Events
"""
EVENTS_CLEANING_STEPS: tuple[str, ...] = (*CLEANING_STEPS, "same_date")

# --------- MERGING ------------------------------------------------
"""
How the values of a descriptor column can be combined when rows are merged.
The configs check these names, and merge_utils.py does the work. The result
has to be the same kind of thing as the values: the median of a BMI is a
BMI, but its variance is not.
"""
CATEGORY_MERGING_RULES: tuple[str, ...] = ("sequence", "unique")

NUMERIC_MERGING_RULES: tuple[str, ...] = ("mean", "median", "min", "max")
