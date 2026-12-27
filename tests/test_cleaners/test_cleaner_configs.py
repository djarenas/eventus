"""CleanerConfig and its children: the rules for episodes and events."""
from __future__ import annotations

import datetime
from dataclasses import fields

import pytest
import yaml

from eventus import EpisodesCleanerConfig, EventsCleanerConfig
from eventus.cleaners.configs import EventConsolidateConfig, MergeConfig
from eventus.cleaners.configs.cleaner_config_base import CleanerConfig

CHILDREN = [EpisodesCleanerConfig, EventsCleanerConfig]

all_classes = pytest.mark.parametrize("cls", CHILDREN)

date_limits = pytest.mark.parametrize("name", ["date_floor", "date_ceiling"])

# Every rule, none of them the default
EPISODES_YAML = """\
normalize_dates: false
parse_dates: false
drop_duplicate_rows: false
date_floor: '2010-01-01'
date_ceiling: '2020-12-31'
coalesce_dates: true
causality_check: swap
merge:
  meaningful_gap_days: 1
  descriptor_cols:
    icd10_condition: unique
    bmi_at_admission: median
"""

EVENTS_YAML = """\
normalize_dates: false
parse_dates: false
drop_duplicate_rows: false
date_floor: '2010-01-01'
date_ceiling: '2020-12-31'
consolidate:
  descriptor_cols:
    triage_level: unique
"""

both_yamls = pytest.mark.parametrize(
    "cls, text",
    [
        (EpisodesCleanerConfig, EPISODES_YAML),
        (EventsCleanerConfig, EVENTS_YAML),
    ],
)


def _fails(error_type, cls, **arguments) -> str:
    """Check that the config cannot be created, and return the message."""
    with pytest.raises(error_type) as error:
        cls(**arguments)
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    return message


# ── The parent ────────────────────────────────────────────────────────────


def test_parent_cannot_be_created():
    with pytest.raises(TypeError) as error:
        CleanerConfig()
    for cls in CHILDREN:
        assert cls.__name__ in str(error.value)


@all_classes
def test_children_repeat_the_inherited_fields_as_they_are(cls):
    """Children restate them for the reader; they must not drift apart."""
    restated = {f.name: (f.type, f.default) for f in fields(cls)}
    for f in fields(CleanerConfig):
        assert f.name in cls.__annotations__
        assert restated[f.name] == (f.type, f.default)


@all_classes
def test_errors_from_the_parent_name_both_classes(cls):
    message = _fails(TypeError, cls, parse_dates="yes")
    assert message.startswith(
        f"[{cls.__name__}] Error: [CleanerConfig] Error: "
    )


# ── Both classes ──────────────────────────────────────────────────────────


def test_defaults():
    shared = {
        "normalize_dates": True,
        "parse_dates": True,
        "drop_duplicate_rows": True,
        "date_floor": "1920-01-01",
        "date_ceiling": "2100-01-01",
    }
    assert EventsCleanerConfig().convert_to_dict() == shared
    assert EpisodesCleanerConfig().convert_to_dict() == {
        **shared,
        "coalesce_dates": False,
        "causality_check": "reject",
    }
    assert EventsCleanerConfig().consolidate is None
    assert EpisodesCleanerConfig().merge is None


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
                "normalize_dates", "parse_dates", "drop_duplicate_rows"
            )
        ],
        (EpisodesCleanerConfig, "coalesce_dates"),
    ],
)
@pytest.mark.parametrize("bad", ["false", 0, 1, None])
def test_what_is_on_or_off_must_be_true_or_false(cls, name, bad):
    message = _fails(TypeError, cls, **{name: bad})
    assert f"'{name}' must be True or False" in message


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
def test_valid_causality_checks(good):
    config = EpisodesCleanerConfig(causality_check=good)
    assert config.causality_check == good


@pytest.mark.parametrize("bad", ["Reject", "drop", "", None])
def test_other_causality_checks_are_not_valid(bad):
    message = _fails(ValueError, EpisodesCleanerConfig, causality_check=bad)
    assert "must be one of ['reject', 'swap']" in message


@pytest.mark.parametrize(
    "cls, name, expected",
    [
        (EpisodesCleanerConfig, "merge", "MergeConfig"),
        (EventsCleanerConfig, "consolidate", "EventConsolidateConfig"),
    ],
)
@pytest.mark.parametrize("bad", [{"descriptor_cols": {}}, 1, True])
def test_nested_configs_must_be_of_their_class(cls, name, expected, bad):
    message = _fails(TypeError, cls, **{name: bad})
    assert f"'{name}' must be of type {expected} or None" in message


# ── From a dictionary ─────────────────────────────────────────────────────


def test_build_episodes_config_from_dict():
    config = EpisodesCleanerConfig.build_from_dict(
        {
            "causality_check": "swap",
            "merge": {
                "meaningful_gap_days": 1,
                "descriptor_cols": {"icd10_condition": "unique"},
            },
        }
    )
    assert config == EpisodesCleanerConfig(
        causality_check="swap",
        merge=MergeConfig(
            meaningful_gap_days=1,
            descriptor_cols={"icd10_condition": "unique"},
        ),
    )


def test_build_events_config_from_dict():
    config = EventsCleanerConfig.build_from_dict(
        {"consolidate": {"descriptor_cols": {"triage_level": "unique"}}}
    )
    assert config == EventsCleanerConfig(
        consolidate=EventConsolidateConfig(
            descriptor_cols={"triage_level": "unique"}
        )
    )


@pytest.mark.parametrize("empty", [None, {}])
def test_an_empty_nested_config_means_none(empty):
    config = EpisodesCleanerConfig.build_from_dict({"merge": empty})
    assert config.merge is None
    config = EventsCleanerConfig.build_from_dict({"consolidate": empty})
    assert config.consolidate is None


def test_build_from_dict_does_not_change_the_dictionary():
    data_dict = {"merge": {"meaningful_gap_days": 1}}
    EpisodesCleanerConfig.build_from_dict(data_dict)
    assert data_dict == {"merge": {"meaningful_gap_days": 1}}


@all_classes
def test_unrecognized_fields(cls):
    with pytest.raises(ValueError) as error:
        cls.build_from_dict({"drop_duplicates": True})
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    assert "unrecognized fields: ['drop_duplicates']" in message
    assert "'drop_duplicate_rows'" in message


@all_classes
@pytest.mark.parametrize("bad", [None, [], "a"])
def test_build_from_dict_needs_a_dictionary(cls, bad):
    with pytest.raises(ValueError, match="must be a mapping") as error:
        cls.build_from_dict(bad)
    assert str(error.value).startswith(f"[{cls.__name__}] Error: ")


# ── YAML ──────────────────────────────────────────────────────────────────


@both_yamls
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
    path.write_text("merge:\n  descriptor_cols: {}\n")
    with pytest.raises(ValueError) as error:
        EpisodesCleanerConfig.build_from_yaml(path)
    message = str(error.value)
    assert message.startswith(
        f"In '{path}': [EpisodesCleanerConfig] Error: [MergeConfig] Error: "
    )


def test_a_config_keeps_its_own_dictionary():
    merge = MergeConfig(
        meaningful_gap_days=1, descriptor_cols={"dx": "unique"}
    )
    config = EpisodesCleanerConfig(merge=merge)
    config.convert_to_dict()["merge"]["descriptor_cols"]["dx"] = "sequence"
    assert config.merge.descriptor_cols == {"dx": "unique"}

    consolidate = EventConsolidateConfig(descriptor_cols={"dx": "unique"})
    consolidate.convert_to_dict()["descriptor_cols"]["dx"] = "sequence"
    assert consolidate.descriptor_cols == {"dx": "unique"}


# ── Printing ──────────────────────────────────────────────────────────────


def test_repr_of_episodes_config():
    config = EpisodesCleanerConfig(merge=MergeConfig(meaningful_gap_days=1))
    assert repr(config) == (
        "EpisodesCleanerConfig(\n"
        "  normalize_dates     : True\n"
        "  parse_dates         : True\n"
        "  drop_duplicate_rows : True\n"
        "  date_floor          : '1920-01-01'\n"
        "  date_ceiling        : '2100-01-01'\n"
        "  coalesce_dates      : False\n"
        "  causality_check     : 'reject'\n"
        "  merge               : MergeConfig(\n"
        "    meaningful_gap_days : 1\n"
        "    descriptor_cols     : {}\n"
        "  )\n"
        ")"
    )


def test_repr_of_events_config():
    assert repr(EventsCleanerConfig()) == (
        "EventsCleanerConfig(\n"
        "  normalize_dates     : True\n"
        "  parse_dates         : True\n"
        "  drop_duplicate_rows : True\n"
        "  date_floor          : '1920-01-01'\n"
        "  date_ceiling        : '2100-01-01'\n"
        "  consolidate         : None\n"
        ")"
    )
