"""Semantics and its children: episodes, events, analysis periods."""
from __future__ import annotations

from dataclasses import fields

import pytest

from eventus import DescriptorColConfig, EpisodeSemantics, EventSemantics
from eventus.semantics.analysis_period_semantics import AnalysisPeriodSemantics
from eventus.semantics.interval_semantics import IntervalSemantics
from eventus.semantics.semantics_base import Semantics

# The columns each class cannot do without
REQUIRED = {
    EpisodeSemantics: {
        "entity_id_col": "patient_id",
        "start_time_col": "admit_date",
        "end_time_col": "discharge_date",
    },
    EventSemantics: {
        "entity_id_col": "patient_id",
        "date_col": "visit_date",
    },
    AnalysisPeriodSemantics: {
        "entity_id_col": "patient_id",
        "start_time_col": "analysis_start",
        "end_time_col": "analysis_end",
    },
}

all_classes = pytest.mark.parametrize("cls", list(REQUIRED))

# Only these two have a start and an end
INTERVALS = [EpisodeSemantics, AnalysisPeriodSemantics]

# Only these two can have defining and descriptor columns
episodes_and_events = pytest.mark.parametrize(
    "cls", [EpisodeSemantics, EventSemantics]
)


def _build(cls, **changes):
    """Build a valid object, with any argument added or replaced."""
    return cls(**{**REQUIRED[cls], **changes})


def _as_yaml(cls):
    return "".join(f"{k}: {v}\n" for k, v in REQUIRED[cls].items())


# ── The parents ───────────────────────────────────────────────────────────


def test_parent_cannot_be_created():
    with pytest.raises(TypeError) as error:
        Semantics(entity_id_col="patient_id")
    for cls in REQUIRED:
        assert cls.__name__ in str(error.value)


def test_interval_parent_cannot_be_created():
    with pytest.raises(TypeError) as error:
        IntervalSemantics(**REQUIRED[EpisodeSemantics])
    message = str(error.value)
    assert message.startswith("[IntervalSemantics] Error: ")
    for cls in REQUIRED:
        assert (cls.__name__ in message) == (cls in INTERVALS)


def test_only_intervals_have_a_start_and_an_end():
    assert issubclass(IntervalSemantics, Semantics)
    for cls in REQUIRED:
        assert issubclass(cls, IntervalSemantics) == (cls in INTERVALS)


@pytest.mark.parametrize(
    "parent, cls",
    [
        *[(Semantics, cls) for cls in [IntervalSemantics, *REQUIRED]],
        *[(IntervalSemantics, cls) for cls in INTERVALS],
    ],
)
def test_children_repeat_the_inherited_fields_as_they_are(parent, cls):
    """Children restate them for the reader; they must not drift apart."""
    restated = {f.name: (f.type, f.default) for f in fields(cls)}
    for f in fields(parent):
        assert f.name in cls.__annotations__
        assert restated[f.name] == (f.type, f.default)


@pytest.mark.parametrize("cls", INTERVALS)
def test_errors_name_every_class_on_the_way(cls):
    with pytest.raises(ValueError) as error:
        _build(cls, start_time_col="")
    assert str(error.value).startswith(
        f"[{cls.__name__}] Error: [IntervalSemantics] Error: "
        f"'start_time_col' must be"
    )
    with pytest.raises(ValueError) as error:
        _build(cls, entity_id_col="")
    assert str(error.value).startswith(
        f"[{cls.__name__}] Error: [IntervalSemantics] Error: "
        f"[Semantics] Error: 'entity_id_col' must be"
    )


# ── All three classes ─────────────────────────────────────────────────────


@pytest.mark.parametrize("cls", [Semantics, IntervalSemantics, *REQUIRED])
def test_arguments_must_be_named(cls):
    with pytest.raises(TypeError, match="positional"):
        cls("visit", "patient_id")


@pytest.mark.parametrize(
    "cls, column", [(cls, col) for cls in REQUIRED for col in REQUIRED[cls]]
)
@pytest.mark.parametrize("bad", ["", "   ", None, 5])
def test_required_columns(cls, column, bad):
    with pytest.raises(ValueError) as error:
        _build(cls, **{column: bad})
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    assert f"'{column}' must be a non-empty string" in message


@pytest.mark.parametrize(
    "cls, column",
    [
        (EpisodeSemantics, "episode_id_col"),
        (EpisodeSemantics, "episode_type_col"),
        (EventSemantics, "event_id_col"),
    ],
)
def test_optional_columns(cls, column):
    assert getattr(_build(cls), column) is None
    assert getattr(_build(cls, **{column: "x"}), column) == "x"
    with pytest.raises(TypeError, match=f"'{column}' must be a non-empty"):
        _build(cls, **{column: ""})


@pytest.mark.parametrize("good", [None, "visit", "Visit_2022", "2022"])
def test_identity_accepts_letters_numbers_underscores(good):
    assert _build(EventSemantics, identity=good).identity == good


@pytest.mark.parametrize(
    "bad, error",
    [
        ("a b", ValueError),
        ("a-b", ValueError),
        ("visita_médica", ValueError),
        ("", TypeError),
        (5, TypeError),
    ],
)
def test_identity_rejects_anything_else(bad, error):
    with pytest.raises(error, match="identity"):
        _build(EventSemantics, identity=bad)


@all_classes
def test_identity_error_shows_an_example(cls):
    with pytest.raises(ValueError, match="e.g. 'inpatient_hospitalization'"):
        _build(cls, identity="a b")


@all_classes
def test_entities_are_named_after_their_column_unless_told_otherwise(cls):
    assert _build(cls).entity_name == REQUIRED[cls]["entity_id_col"]
    assert _build(cls, entity_name="patients").entity_name == "patients"


@all_classes
@pytest.mark.parametrize("bad", ["", "  ", 5, ["patients"]])
def test_entity_name_must_be_text(cls, bad):
    with pytest.raises(TypeError) as error:
        _build(cls, entity_name=bad)
    message = str(error.value)
    assert message.startswith(f"[{cls.__name__}] Error: ")
    assert "'entity_name' must be a non-empty string or None" in message


@all_classes
def test_time_resolution_is_day_unless_told_otherwise(cls, recwarn):
    assert _build(cls).time_resolution == "day"
    assert _build(cls, time_resolution="day").time_resolution == "day"
    assert len(recwarn) == 0


@all_classes
@pytest.mark.parametrize("finer", ["hour", "minute", "second"])
def test_finer_time_resolution_warns_that_it_is_not_used_yet(cls, finer):
    with pytest.warns(UserWarning, match=f"'{finer}' is not used") as caught:
        assert _build(cls, time_resolution=finer).time_resolution == finer
    # the warning points at the user's line, not at eventus
    assert caught[0].filename == __file__


@pytest.mark.parametrize("bad", ["days", "Day", "", None, 1, ["day"]])
def test_time_resolution_rejects_anything_else(bad):
    with pytest.raises(ValueError, match="'time_resolution' must be one of"):
        _build(EventSemantics, time_resolution=bad)


# ── Defining and descriptor columns: episodes and events ──────────────────


@episodes_and_events
@pytest.mark.parametrize(
    "bad, error, message",
    [
        ("hospital_id", TypeError, "must be a list"),
        (["hospital_id", ""], ValueError, "Item at index 1"),
        (["hospital_id", 5], ValueError, "Item at index 1"),
        (["hospital_id", "hospital_id"], ValueError, "duplicate entry"),
    ],
)
def test_wrong_defining_columns(cls, bad, error, message):
    with pytest.raises(error, match=message) as caught:
        _build(cls, also_defined_by=bad)
    assert "Example:\n    also_defined_by:" in str(caught.value)


@episodes_and_events
@pytest.mark.parametrize(
    "bad, error, message",
    [
        (["dx"], TypeError, "must be a dict"),
        ({"": "category"}, ValueError, "keys in 'descriptor_cols'"),
        (
            {"dx": "category"},
            TypeError,
            "Use: DescriptorColConfig(type='category')",
        ),
        (
            {"dx": {"type": "category"}},
            TypeError,
            "Use: DescriptorColConfig.from_dict({'type': 'category'})",
        ),
        ({"dx": 5}, TypeError, "must be a DescriptorColConfig, got int"),
    ],
)
def test_wrong_descriptor_columns_say_how_to_fix_it(cls, bad, error, message):
    with pytest.raises(error) as caught:
        _build(cls, descriptor_cols=bad)
    assert message in str(caught.value)
    assert "Example:\n    descriptor_cols:" in str(caught.value)


@episodes_and_events
def test_column_cannot_be_defining_and_descriptor(cls):
    dx = DescriptorColConfig(type="category")
    with pytest.raises(ValueError, match=r"cannot appear in both.*\['dx'\]"):
        _build(cls, also_defined_by=["dx"], descriptor_cols={"dx": dx})


@episodes_and_events
def test_metadata_cols_lists_defining_then_descriptors(cls):
    dx = DescriptorColConfig(type="category")
    sem = _build(
        cls, also_defined_by=["hospital_id"], descriptor_cols={"dx": dx}
    )
    assert sem.metadata_cols == ["hospital_id", "dx"]
    assert _build(cls).metadata_cols == []


# ── Analysis periods have neither ─────────────────────────────────────────


def test_analysis_period_with_a_defining_column_says_why():
    with pytest.raises(ValueError, match="one period per entity") as error:
        _build(AnalysisPeriodSemantics, also_defined_by=["hospital_id"])
    assert "'also_defined_by' must be left out" in str(error.value)


def test_analysis_period_with_a_descriptor_column_says_why():
    dx = DescriptorColConfig(type="category")
    with pytest.raises(ValueError, match="Descriptors are not supported"):
        _build(AnalysisPeriodSemantics, descriptor_cols={"dx": dx})


def test_analysis_period_yaml_with_a_defining_column_says_why(write_yaml):
    text = _as_yaml(AnalysisPeriodSemantics)
    text += "also_defined_by: [hospital_id]\n"
    with pytest.raises(ValueError, match="one period per entity"):
        AnalysisPeriodSemantics.build_from_yaml(write_yaml(text))


# ── Dictionaries and YAML ─────────────────────────────────────────────────


@episodes_and_events
def test_build_from_dict(cls):
    raw = {**REQUIRED[cls], "descriptor_cols": {"dx": {"type": "category"}}}
    dx = DescriptorColConfig(type="category")
    assert cls.build_from_dict(raw) == _build(cls, descriptor_cols={"dx": dx})
    # the dictionary passed in is not changed
    assert raw["descriptor_cols"] == {"dx": {"type": "category"}}


@all_classes
def test_yaml_saves_only_what_is_set(cls, tmp_path):
    path = tmp_path / "semantics.yaml"
    _build(cls, identity="x").save_to_yaml(path)
    assert path.read_text() == (
        "identity: x\n"
        + _as_yaml(cls)
        + f"entity_name: {REQUIRED[cls]['entity_id_col']}\n"
        + "time_resolution: day\n"
    )
    assert cls.build_from_yaml(path) == _build(cls, identity="x")


@episodes_and_events
def test_yaml_round_trip_with_every_kind_of_column(cls, tmp_path):
    path = tmp_path / "semantics.yaml"
    sem = _build(
        cls,
        also_defined_by=["hospital_id"],
        descriptor_cols={
            "bmi": DescriptorColConfig(type="numeric", timeline="sequence")
        },
    )
    sem.save_to_yaml(path)
    assert path.read_text().startswith("identity: null\n" + _as_yaml(cls))
    assert cls.build_from_yaml(path) == sem


@all_classes
def test_yaml_missing_or_unknown_field(cls, write_yaml):
    with pytest.raises(ValueError, match="missing required fields"):
        cls.build_from_yaml(write_yaml("identity: x\n"))
    with pytest.raises(ValueError, match=r"unrecognized.*\['typo'\]"):
        cls.build_from_yaml(write_yaml(_as_yaml(cls) + "typo: x\n"))


@all_classes
def test_yaml_errors_name_the_file_and_the_class(cls, write_yaml):
    path = write_yaml("identity: x\n")
    with pytest.raises(ValueError) as error:
        cls.build_from_yaml(path)
    assert str(error.value).startswith(f"In '{path}': [{cls.__name__}] Error")


@pytest.mark.parametrize("text", ["", "- a\n- b\n", "just text\n"])
def test_yaml_must_be_a_mapping(write_yaml, text):
    with pytest.raises(ValueError, match="must be a mapping"):
        EventSemantics.build_from_yaml(write_yaml(text))


def test_yaml_descriptors_must_be_a_mapping(write_yaml):
    text = _as_yaml(EventSemantics) + "descriptor_cols: [dx]\n"
    with pytest.raises(TypeError, match="must be a mapping, got list"):
        EventSemantics.build_from_yaml(write_yaml(text))


@all_classes
@pytest.mark.parametrize("name", ["also_defined_by", "descriptor_cols"])
def test_yaml_with_a_column_field_left_empty(cls, write_yaml, name):
    """Without its hospitals, stays in two of them could be merged."""
    path = write_yaml(_as_yaml(cls) + f"{name}:\n  # hospital_id\n")
    with pytest.raises(ValueError) as error:
        cls.build_from_yaml(path)
    assert str(error.value) == (
        f"In '{path}': [{cls.__name__}] Error: {name!r} is empty. "
        f"Write its columns. If there are none, leave it out."
    )


@episodes_and_events
def test_yaml_can_say_that_there_are_no_columns(cls, write_yaml):
    text = _as_yaml(cls) + "also_defined_by: []\ndescriptor_cols: {}\n"
    assert cls.build_from_yaml(write_yaml(text)).metadata_cols == []


# ── Printing ──────────────────────────────────────────────────────────────


def test_repr_layout():
    dx = DescriptorColConfig(type="category")
    sem = _build(
        EventSemantics, identity="ed_visit", descriptor_cols={"dx": dx}
    )
    assert repr(sem) == (
        "EventSemantics(\n"
        "  identity        : 'ed_visit'\n"
        "  entity_id_col   : 'patient_id'\n"
        "  date_col        : 'visit_date'\n"
        "  also_defined_by : []\n"
        "  descriptor_cols : ['dx']\n"
        ")"
    )


@all_classes
def test_repr_shows_the_columns_of_each_class(cls):
    text = repr(_build(cls))
    assert text.startswith(f"{cls.__name__}(")
    for column, name in REQUIRED[cls].items():
        assert column in text and repr(name) in text
    if cls is not AnalysisPeriodSemantics:
        assert "also_defined_by" in text and "descriptor_cols" in text
