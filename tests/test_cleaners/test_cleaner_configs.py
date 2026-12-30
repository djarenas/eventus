"""CleanerConfig and its children: the rules for each kind of data."""
from __future__ import annotations

import datetime
from dataclasses import fields

import pytest
import yaml

from eventus import (
    AnalysisPeriodsCleanerConfig,
    DescriptorColConfig,
    EpisodesCleanerConfig,
    EventsCleanerConfig,
    EventSemantics
)
from eventus.cleaners.configs import EventsMergeConfig, IntervalsMergeConfig
from eventus.cleaners.configs.cleaner_config_base import CleanerConfig
from eventus.cleaners.configs.intervals_cleaner_config import (
    IntervalsCleanerConfig
)
from eventus.cleaners.configs.merge_config_base import MergeConfig

CHILDREN = [
    EpisodesCleanerConfig, EventsCleanerConfig, AnalysisPeriodsCleanerConfig
]

all_classes = pytest.mark.parametrize("cls", CHILDREN)

date_limits = pytest.mark.parametrize("name", ["date_floor", "date_ceiling"])

# Every rule, none of them the default
EPISODES_YAML = """\
input_date_format: '%m/%d/%Y'
missing_names:
- N/A
- -99
drop_columns_not_in_semantics: false
drop_duplicate_rows: false
date_floor: '2010-01-01'
date_ceiling: '2020-12-31'
merge_config:
  descriptor_cols:
    icd10_condition: unique
    bmi_at_admission: median
  keep_original_rows: true
  meaningful_gap_days: 1
coalesce_dates: true
causality_errors: swap
"""

EVENTS_YAML = """\
input_date_format: '%m/%d/%Y'
missing_names:
- N/A
- -99
drop_columns_not_in_semantics: false
drop_duplicate_rows: false
date_floor: '2010-01-01'
date_ceiling: '2020-12-31'
merge_config:
  descriptor_cols:
    triage_level: unique
  keep_original_rows: true
"""

ANALYSIS_PERIODS_YAML = """\
input_date_format: '%m/%d/%Y'
missing_names:
- N/A
- -99
drop_columns_not_in_semantics: false
drop_duplicate_rows: false
date_floor: '2010-01-01'
date_ceiling: '2020-12-31'
merge_config:
  descriptor_cols: {}
  keep_original_rows: true
  meaningful_gap_days: 1
coalesce_dates: true
causality_errors: swap
several_periods: longest
"""

all_yamls = pytest.mark.parametrize(
    "cls, text",
    [
        (EpisodesCleanerConfig, EPISODES_YAML),
        (EventsCleanerConfig, EVENTS_YAML),
        (AnalysisPeriodsCleanerConfig, ANALYSIS_PERIODS_YAML),
    ],
)


def _fails(error_type, cls, **arguments) -> str:
    """Check that the config cannot be created, and return the message."""
    with pytest.raises(error_type) as error:
        cls(**arguments)
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    return message


# ── The parents ───────────────────────────────────────────────────────────


def test_parent_cannot_be_created():
    with pytest.raises(TypeError) as error:
        CleanerConfig()
    for cls in CHILDREN:
        assert cls.__name__ in str(error.value)


def test_interval_parent_cannot_be_created():
    with pytest.raises(TypeError) as error:
        IntervalsCleanerConfig()
    message = str(error.value)
    assert message.startswith("[IntervalsCleanerConfig] Error: ")
    assert "EpisodesCleanerConfig" in message
    assert "AnalysisPeriodsCleanerConfig" in message
    assert "EventsCleanerConfig" not in message


@pytest.mark.parametrize(
    "parent, cls",
    [
        (CleanerConfig, IntervalsCleanerConfig),
        (CleanerConfig, EpisodesCleanerConfig),
        (CleanerConfig, EventsCleanerConfig),
        (CleanerConfig, AnalysisPeriodsCleanerConfig),
        (IntervalsCleanerConfig, EpisodesCleanerConfig),
        (IntervalsCleanerConfig, AnalysisPeriodsCleanerConfig),
    ],
)
def test_children_repeat_the_inherited_fields_as_they_are(parent, cls):
    """Children restate them for the reader; they must not drift apart."""
    assert issubclass(cls, parent)
    restated = {f.name: (f.type, f.default) for f in fields(cls)}
    for f in fields(parent):
        assert f.name in cls.__annotations__
        if f.name == "merge_config" and parent is CleanerConfig:
            # each child has its own class for it
            assert restated[f.name][1] is None
            continue
        assert restated[f.name] == (f.type, f.default)


def test_events_have_no_rules_about_a_start_and_an_end():
    assert not issubclass(EventsCleanerConfig, IntervalsCleanerConfig)
    for name in ("coalesce_dates", "causality_errors"):
        with pytest.raises(TypeError, match=name):
            EventsCleanerConfig(**{name: "reject"})
    # nor about the gap between them
    merge = IntervalsMergeConfig(meaningful_gap_days=1)
    with pytest.raises(TypeError, match="must be of type EventsMergeConfig"):
        EventsCleanerConfig(merge_config=merge)


@all_classes
def test_errors_from_the_parent_name_both_classes(cls):
    message = _fails(TypeError, cls, drop_duplicate_rows="yes")
    between = (
        "[IntervalsCleanerConfig] Error: "
        if issubclass(cls, IntervalsCleanerConfig)
        else ""
    )
    assert message.startswith(
        f"[{cls.__name__}] Error: {between}[CleanerConfig] Error: "
    )


# ── Both classes ──────────────────────────────────────────────────────────


def test_defaults():
    shared = {
        "input_date_format": None,
        "missing_names": None,
        "drop_columns_not_in_semantics": True,
        "drop_duplicate_rows": True,
        "date_floor": "1920-01-01",
        "date_ceiling": "2100-01-01",
    }
    assert EventsCleanerConfig().convert_to_dict() == shared
    assert EpisodesCleanerConfig().convert_to_dict() == {
        **shared,
        "coalesce_dates": False,
        "causality_errors": "reject",
    }
    assert EventsCleanerConfig().merge_config is None
    assert EpisodesCleanerConfig().merge_config is None


@all_classes
def test_arguments_must_be_named(cls):
    with pytest.raises(TypeError, match="positional"):
        cls(True)


@pytest.mark.parametrize(
    "cls, name",
    [
        *[
            (cls, name)
            for cls in CHILDREN
            for name in (
                "drop_columns_not_in_semantics", "drop_duplicate_rows"
            )
        ],
        (EpisodesCleanerConfig, "coalesce_dates"),
    ],
)
@pytest.mark.parametrize("bad", ["false", 0, 1, None])
def test_what_is_on_or_off_must_be_true_or_false(cls, name, bad):
    message = _fails(TypeError, cls, **{name: bad})
    assert f"'{name}' must be True or False" in message


# ── The date format of the raw data ───────────────────────────────────────


@all_classes
@pytest.mark.parametrize(
    "good",
    [
        "%m/%d/%Y",
        "%d.%m.%y",
        "%Y%m%d",
        "%d-%b-%Y",
        "%Y-%j",
        "%m/%d/%Y %H:%M",
    ],
)
def test_date_formats_with_a_year_a_month_and_a_day(cls, good):
    assert cls(input_date_format=good).input_date_format == good


@all_classes
@pytest.mark.parametrize(
    "bad", ["%m/%d", "%Y-%m", "%Y", "%d/%Y", "%H:%M", "%Q", "hello", ""]
)
def test_other_date_formats_cannot_be_read(cls, bad):
    message = _fails(ValueError, cls, input_date_format=bad)
    assert "must have a year, a month, and a day" in message
    assert message.endswith(f"got {bad!r}")


@all_classes
@pytest.mark.parametrize("bad", [5, True, ["%m/%d/%Y"]])
def test_date_format_must_be_text(cls, bad):
    message = _fails(TypeError, cls, input_date_format=bad)
    assert "'input_date_format' must be text such as '%m/%d/%Y'" in message


# ── How the raw data writes a missing value ───────────────────────────────


@all_classes
@pytest.mark.parametrize("good", [None, [], ["N/A"], ["N/A", -99, 9.5, ""]])
def test_missing_names_are_text_or_numbers(cls, good):
    assert cls(missing_names=good).missing_names == good


@all_classes
@pytest.mark.parametrize("bad", ["N/A", -99, ("N/A",), {"N/A": 1}])
def test_missing_names_must_be_a_list(cls, bad):
    message = _fails(TypeError, cls, missing_names=bad)
    assert "'missing_names' must be a list such as ['N/A', -99]" in message


@all_classes
@pytest.mark.parametrize("text", ["no", "null", "[1]"])
def test_a_missing_name_that_yaml_reads_as_something_else(
    cls, text, tmp_path
):
    path = tmp_path / "config.yaml"
    path.write_text(f"missing_names: ['N/A', {text}]\n")
    with pytest.raises(TypeError) as error:
        cls.build_from_yaml(path)
    assert "'missing_names' must be text or numbers" in str(error.value)
    assert "put quotes around text" in str(error.value)


@all_classes
def test_the_dictionary_has_its_own_list_of_names(cls):
    config = cls(missing_names=["N/A"])
    config.convert_to_dict()["missing_names"].append("unknown")
    assert config.missing_names == ["N/A"]


# ── Date limits ───────────────────────────────────────────────────────────


@all_classes
@date_limits
@pytest.mark.parametrize(
    "good",
    [
        "2010-01-31",
        "2010-01-31 08:00",
        "2010-01-31 08:30",
        "2010-01-31 08:30:15",
    ],
)
def test_date_limits_are_written_in_our_formats(cls, name, good):
    assert getattr(cls(**{name: good}), name) == good


@all_classes
@date_limits
@pytest.mark.parametrize(
    "bad",
    [
        "01/02/2010",
        "2010-1-2",
        "20100102",
        "2010-02-30",
        "2010-01-02 8:30",
        "2010-01-02T08:30Z",
        "NaT",
        "hello",
        "",
    ],
)
def test_other_date_formats_are_not_accepted(cls, name, bad):
    message = _fails(ValueError, cls, **{name: bad})
    assert f"'{name}' must be a date such as '2010-01-01'" in message
    assert message.endswith(f"got {bad!r}")


@all_classes
@date_limits
@pytest.mark.parametrize("bad", [20100102, 2010.0, None, ["2010-01-02"]])
def test_date_limits_must_be_dates(cls, name, bad):
    message = _fails(TypeError, cls, **{name: bad})
    assert f"'{name}' must be a date such as '2010-01-01'" in message


@all_classes
@pytest.mark.parametrize("floor", ["2020-01-01", "2020-01-02"])
def test_the_floor_is_before_the_ceiling(cls, floor):
    message = _fails(
        ValueError, cls, date_floor=floor, date_ceiling="2020-01-01"
    )
    assert f"date_floor ({floor}) must be before date_ceiling" in message


@all_classes
def test_a_date_without_quotes_is_kept_as_text(cls, tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("date_floor: 2010-01-31\n")
    assert yaml.safe_load(path.read_text()) == {
        "date_floor": datetime.date(2010, 1, 31)
    }
    assert cls.build_from_yaml(path).date_floor == "2010-01-31"


# ── What each child adds ──────────────────────────────────────────────────


@pytest.mark.parametrize("good", ["reject", "swap"])
def test_valid_causality_errors(good):
    config = EpisodesCleanerConfig(causality_errors=good)
    assert config.causality_errors == good


@pytest.mark.parametrize("bad", ["Reject", "drop", "", None])
def test_nothing_else_can_be_done_with_causality_errors(bad):
    message = _fails(ValueError, EpisodesCleanerConfig, causality_errors=bad)
    assert "must be one of ['reject', 'swap']" in message


@pytest.mark.parametrize(
    "good", ["reject", "first", "last", "longest", "first_to_last"]
)
def test_valid_several_periods(good):
    config = AnalysisPeriodsCleanerConfig(several_periods=good)
    assert config.several_periods == good


@pytest.mark.parametrize("bad", ["First", "shortest", "", None, ["first"]])
def test_nothing_else_can_be_done_with_several_periods(bad):
    message = _fails(
        ValueError, AnalysisPeriodsCleanerConfig, several_periods=bad
    )
    assert (
        "must be one of "
        "['reject', 'first', 'last', 'longest', 'first_to_last']"
    ) in message


def test_only_analysis_periods_have_several_periods():
    assert AnalysisPeriodsCleanerConfig().several_periods == "reject"
    for cls in (EpisodesCleanerConfig, EventsCleanerConfig):
        with pytest.raises(TypeError, match="several_periods"):
            cls(several_periods="reject")


@pytest.mark.parametrize(
    "cls, name, expected",
    [
        (EpisodesCleanerConfig, "merge_config", "IntervalsMergeConfig"),
        (AnalysisPeriodsCleanerConfig, "merge_config", "IntervalsMergeConfig"),
        (EventsCleanerConfig, "merge_config", "EventsMergeConfig"),
    ],
)
@pytest.mark.parametrize("bad", [{"descriptor_cols": {}}, 1, True])
def test_nested_configs_must_be_of_their_class(cls, name, expected, bad):
    message = _fails(TypeError, cls, **{name: bad})
    assert f"'{name}' must be of type {expected} or None" in message


# ── The rules for merging ─────────────────────────────────────────────────


# How to build each class with only what it needs
MERGE_CONFIGS = {
    IntervalsMergeConfig: {"meaningful_gap_days": 1},
    EventsMergeConfig: {},
}

both_merges = pytest.mark.parametrize("cls", list(MERGE_CONFIGS))


def _fails_to_merge(error_type, cls, **changes) -> str:
    """As _fails(), but starting from what the class needs."""
    return _fails(error_type, cls, **{**MERGE_CONFIGS[cls], **changes})


def test_merge_parent_cannot_be_created():
    with pytest.raises(TypeError) as error:
        MergeConfig()
    message = str(error.value)
    assert message.startswith("[MergeConfig] Error: ")
    assert "Use IntervalsMergeConfig or EventsMergeConfig" in message


@both_merges
def test_merge_children_repeat_the_inherited_fields_as_they_are(cls):
    restated = {
        f.name: (f.type, f.default, f.default_factory) for f in fields(cls)
    }
    for f in fields(MergeConfig):
        assert f.name in cls.__annotations__
        assert restated[f.name] == (f.type, f.default, f.default_factory)


def test_defaults_for_merging():
    assert EventsMergeConfig().convert_to_dict() == {
        "descriptor_cols": {}, "keep_original_rows": False
    }
    assert IntervalsMergeConfig(meaningful_gap_days=1).convert_to_dict() == {
        "descriptor_cols": {},
        "keep_original_rows": False,
        "meaningful_gap_days": 1,
    }


@both_merges
def test_merge_arguments_must_be_named(cls):
    with pytest.raises(TypeError, match="positional"):
        cls({"dx": "unique"}, **MERGE_CONFIGS[cls])


@both_merges
@pytest.mark.parametrize("bad", ["yes", 1, None])
def test_keep_original_rows_is_true_or_false(cls, bad):
    message = _fails_to_merge(TypeError, cls, keep_original_rows=bad)
    assert message == (
        f"[{cls.__name__}] Error: [MergeConfig] Error: "
        f"'keep_original_rows' must be True or False, "
        f"got {type(bad).__name__} {bad!r}"
    )


@both_merges
@pytest.mark.parametrize("bad", [None, ["dx"], "dx"])
def test_the_rules_are_a_dictionary(cls, bad):
    message = _fails_to_merge(TypeError, cls, descriptor_cols=bad)
    assert "'descriptor_cols' must be a dictionary" in message


@both_merges
@pytest.mark.parametrize("rule", ["variance", "sum", "Median", "", ["max"]])
def test_only_these_rules_for_merging(cls, rule):
    """The variance of a BMI is not a BMI, so it is not a way to merge."""
    message = _fails_to_merge(ValueError, cls, descriptor_cols={"bmi": rule})
    assert f"there is no rule {rule!r}, for column 'bmi'" in message
    assert message.endswith(
        "Valid rules: "
        "['sequence', 'unique', 'mean', 'median', 'min', 'max']"
    )


@pytest.mark.parametrize("good", [0, 1, 30])
def test_a_gap_is_zero_or_more_days(good):
    config = IntervalsMergeConfig(meaningful_gap_days=good)
    assert config.meaningful_gap_days == good


@pytest.mark.parametrize(
    "bad, error_type, expected",
    [
        (1.5, TypeError, "must be a whole number, got float 1.5"),
        ("1", TypeError, "must be a whole number, got str '1'"),
        (True, TypeError, "must be a whole number, got bool True"),
        (None, TypeError, "must be a whole number, got NoneType None"),
        (-1, ValueError, "must not be negative, got -1"),
    ],
)
def test_other_gaps_are_not_accepted(bad, error_type, expected):
    message = _fails(
        error_type, IntervalsMergeConfig, meaningful_gap_days=bad
    )
    assert message.endswith(f"'meaningful_gap_days' {expected}")
    # and not rounded when they come from a YAML
    with pytest.raises(error_type):
        IntervalsMergeConfig.build_from_dict({"meaningful_gap_days": bad})


def test_the_gap_must_be_given():
    with pytest.raises(ValueError) as error:
        IntervalsMergeConfig.build_from_dict({"descriptor_cols": {}})
    assert str(error.value) == (
        "[IntervalsMergeConfig] Error: missing required fields: "
        "['meaningful_gap_days']"
    )


@both_merges
@pytest.mark.parametrize("bad", [None, [], "a"])
def test_the_rules_for_merging_are_built_from_a_dictionary(cls, bad):
    with pytest.raises(ValueError, match="must be a mapping") as error:
        cls.build_from_dict(bad)
    assert str(error.value).startswith(f"[{cls.__name__}] Error: ")


@both_merges
@pytest.mark.parametrize(
    "rules, expected",
    [
        ({"hospital": "unique"}, "in also_defined_by: ['hospital']"),
        ({"weight": "mean"}, "not in the descriptor_cols"),
        ({"bmi": "unique"}, "'unique' is not for column 'bmi', which is num"),
        ({"dx": "median"}, "'median' is not for column 'dx', which is cat"),
    ],
)
def test_rules_that_do_not_fit_the_semantics(cls, rules, expected):
    config = cls(**MERGE_CONFIGS[cls], descriptor_cols=rules)
    with pytest.raises(ValueError) as error:
        config.validate_against_semantics(_visits())
    assert str(error.value).startswith(f"[{cls.__name__}] Error: ")
    assert expected in str(error.value)


@both_merges
@pytest.mark.parametrize(
    "rules",
    [
        {"bmi": "max", "dx": "unique"},
        # a category with no rule is a sequence
        {"bmi": "max"},
    ],
)
def test_rules_that_fit_the_semantics(cls, rules):
    config = cls(**MERGE_CONFIGS[cls], descriptor_cols=rules)
    config.validate_against_semantics(_visits())


@both_merges
@pytest.mark.parametrize("rules", [{}, {"dx": "unique"}])
def test_every_numeric_column_needs_a_rule(cls, rules):
    """Joined as text, a BMI of 20 and one of 30 would be '20 | 30'."""
    config = cls(**MERGE_CONFIGS[cls], descriptor_cols=rules)
    with pytest.raises(ValueError) as error:
        config.validate_against_semantics(_visits())
    assert str(error.value) == (
        f"[{cls.__name__}] Error: these numeric columns have no rule to "
        f"merge them: ['bmi']. Add them to the descriptor_cols of "
        f"merge_config, with one of ['mean', 'median', 'min', 'max']."
    )


def _visits():
    """Visits defined by hospital, with a number and a category."""
    return EventSemantics(
        entity_id_col="person",
        date_col="visit_date",
        also_defined_by=["hospital"],
        descriptor_cols={
            "bmi": DescriptorColConfig(type="numeric"),
            "dx": DescriptorColConfig(type="category"),
        },
    )


# ── From a dictionary ─────────────────────────────────────────────────────


def test_build_episodes_config_from_dict():
    config = EpisodesCleanerConfig.build_from_dict(
        {
            "causality_errors": "swap",
            "merge_config": {
                "meaningful_gap_days": 1,
                "descriptor_cols": {"icd10_condition": "unique"},
            },
        }
    )
    assert config == EpisodesCleanerConfig(
        causality_errors="swap",
        merge_config=IntervalsMergeConfig(
            meaningful_gap_days=1,
            descriptor_cols={"icd10_condition": "unique"},
        ),
    )


def test_build_events_config_from_dict():
    config = EventsCleanerConfig.build_from_dict(
        {"merge_config": {"descriptor_cols": {"triage_level": "unique"}}}
    )
    assert config == EventsCleanerConfig(
        merge_config=EventsMergeConfig(
            descriptor_cols={"triage_level": "unique"}
        )
    )


@all_classes
@pytest.mark.parametrize("empty", [None, {}])
def test_an_empty_merge_config_is_not_accepted(cls, empty):
    """Nobody would know that the rows were not merged."""
    with pytest.raises(ValueError) as error:
        cls.build_from_dict({"merge_config": empty})
    assert str(error.value) == (
        f"[{cls.__name__}] Error: 'merge_config' is empty. Write its rules, "
        f"or leave it out if you do not want to merge."
    )
    # leaving it out is how to say no
    assert cls.build_from_dict({}).merge_config is None


@all_classes
@pytest.mark.parametrize("bad", [False, [], "", "no"])
def test_a_merge_config_must_be_a_section(cls, bad):
    with pytest.raises(ValueError, match="must be a mapping"):
        cls.build_from_dict({"merge_config": bad})


def test_visits_can_be_merged_with_no_rules_for_any_column():
    config = EventsCleanerConfig.build_from_dict(
        {"merge_config": {"descriptor_cols": {}}}
    )
    assert config.merge_config == EventsMergeConfig()


def test_build_from_dict_does_not_change_the_dictionary():
    data_dict = {"merge_config": {"meaningful_gap_days": 1}}
    EpisodesCleanerConfig.build_from_dict(data_dict)
    assert data_dict == {"merge_config": {"meaningful_gap_days": 1}}


@all_classes
def test_unrecognized_fields(cls):
    with pytest.raises(ValueError) as error:
        cls.build_from_dict({"drop_duplicates": True})
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    assert "unrecognized fields: ['drop_duplicates']" in message
    assert "'drop_duplicate_rows'" in message


@pytest.mark.parametrize(
    "cls, start",
    [
        (EpisodesCleanerConfig, "[IntervalsMergeConfig] Error: "),
        (EventsCleanerConfig, "[EventsMergeConfig] Error: "),
    ],
)
@pytest.mark.parametrize(
    "typo", ["descriptor_col", "keep_orignal_rows", "meaningful_gap_day", 5]
)
def test_unrecognized_fields_in_the_rules_for_merging(cls, start, typo):
    """If they were ignored, a BMI of 20 and 30 would be '20 | 30'."""
    with pytest.raises(ValueError) as error:
        cls.build_from_dict({"merge_config": {typo: {"bmi": "median"}}})
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: {start}")
    assert f"unrecognized fields: [{typo!r}]. " in message
    assert "'descriptor_cols', 'keep_original_rows'" in message


@all_classes
@pytest.mark.parametrize("bad", [None, [], "a"])
def test_build_from_dict_needs_a_dictionary(cls, bad):
    with pytest.raises(ValueError, match="must be a mapping") as error:
        cls.build_from_dict(bad)
    assert str(error.value).startswith(f"[{cls.__name__}] Error: ")


# ── YAML ──────────────────────────────────────────────────────────────────


@all_yamls
def test_yaml_round_trip(cls, text, tmp_path):
    original = tmp_path / "original.yaml"
    original.write_text(text)
    config = cls.build_from_yaml(original)

    saved = tmp_path / "saved.yaml"
    config.save_to_yaml(saved)
    assert saved.read_text() == text
    assert cls.build_from_yaml(saved) == config


def test_errors_name_the_file_and_every_class(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("merge_config:\n  descriptor_cols: {}\n")
    with pytest.raises(ValueError) as error:
        EpisodesCleanerConfig.build_from_yaml(path)
    message = str(error.value)
    assert message.startswith(
        f"In '{path}': [EpisodesCleanerConfig] Error: "
        f"[IntervalsMergeConfig] Error: "
    )


def test_a_config_keeps_its_own_dictionary():
    merge = IntervalsMergeConfig(
        meaningful_gap_days=1, descriptor_cols={"dx": "unique"}
    )
    config = EpisodesCleanerConfig(merge_config=merge)
    as_dict = config.convert_to_dict()
    as_dict["merge_config"]["descriptor_cols"]["dx"] = "sequence"
    assert config.merge_config.descriptor_cols == {"dx": "unique"}

    # nor is it the one in the dictionary it was built from
    as_dict = {"descriptor_cols": {"dx": "unique"}}
    merge   = EventsMergeConfig.build_from_dict(as_dict)
    as_dict["descriptor_cols"]["dx"] = "sequence"
    assert merge.descriptor_cols == {"dx": "unique"}


# ── Printing ──────────────────────────────────────────────────────────────


def test_repr_of_episodes_config():
    config = EpisodesCleanerConfig(
        merge_config=IntervalsMergeConfig(meaningful_gap_days=1)
    )
    assert repr(config) == (
        "EpisodesCleanerConfig(\n"
        "  input_date_format   : None\n"
        "  missing_names       : None\n"
        "  drop_columns_not_in_semantics: True\n"
        "  drop_duplicate_rows : True\n"
        "  date_floor          : '1920-01-01'\n"
        "  date_ceiling        : '2100-01-01'\n"
        "  merge_config        : IntervalsMergeConfig(\n"
        "    descriptor_cols     : {}\n"
        "    keep_original_rows  : False\n"
        "    meaningful_gap_days : 1\n"
        "  )\n"
        "  coalesce_dates      : False\n"
        "  causality_errors    : 'reject'\n"
        ")"
    )


def test_repr_of_events_config():
    assert repr(EventsCleanerConfig()) == (
        "EventsCleanerConfig(\n"
        "  input_date_format   : None\n"
        "  missing_names       : None\n"
        "  drop_columns_not_in_semantics: True\n"
        "  drop_duplicate_rows : True\n"
        "  date_floor          : '1920-01-01'\n"
        "  date_ceiling        : '2100-01-01'\n"
        "  merge_config        : None\n"
        ")"
    )


@all_classes
def test_repr_shows_how_dates_are_read(cls):
    assert (
        "  input_date_format   : '%d/%m/%Y'  "
        "(02/01/2022 is January 2, 2022)\n"
    ) in repr(cls(input_date_format="%d/%m/%Y"))
