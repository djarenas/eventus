"""Observation periods derived from episodes."""
from __future__ import annotations

import pandas as pd

import eventus


def test_construct_from_episodes_with_defining_columns():
    sem = eventus.EpisodeSemantics(
        identity="stay",
        entity_id_col="id",
        start_time_col="start",
        end_time_col="end",
        also_defined_by=["hospital_id"],
        descriptor_cols={"dx": eventus.DescriptorColConfig(type="category")},
    )
    stays = pd.DataFrame(
        {
            "id": [1, 1, 2],
            "start": ["2022-01-01", "2022-03-01", "2022-05-01"],
            "end": ["2022-01-05", "2022-03-09", "2022-05-02"],
            "hospital_id": ["A", "B", "A"],
            "dx": ["x", "y", "z"],
        }
    )
    episodes = eventus.Episodes(stays, sem)

    obs = eventus.ObsPeriodPerEntity.construct_from_episodes(
        episodes, identity="window"
    )

    got = obs.data.set_index("id")
    assert got.loc[1, "start"] == pd.Timestamp("2022-01-01")
    assert got.loc[1, "end"] == pd.Timestamp("2022-03-09")
    assert obs.identity == "window"
    assert episodes.semantics.also_defined_by == ["hospital_id"]
