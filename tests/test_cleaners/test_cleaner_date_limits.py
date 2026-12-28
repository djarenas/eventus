"""Date limits must hold after a start/end swap."""
from __future__ import annotations

import pandas as pd
import pytest

import eventus


def _clean_with_swap(start, end):
    sem = eventus.EpisodeSemantics(
        identity="stay",
        entity_id_col="id",
        start_time_col="start",
        end_time_col="end",
    )
    raw = pd.DataFrame(
        {
            "id": [1, 2],
            "start": [start, "2022-02-01"],
            "end": [end, "2022-02-05"],
        }
    )
    config = eventus.EpisodesCleanerConfig(causality_errors="swap")
    cleaner = eventus.EpisodesCleaner(raw, sem, config)
    return cleaner, cleaner.clean()


@pytest.mark.parametrize(
    "start, end, reason",
    [
        ("2200-01-01", "2022-01-01", "after_date_ceiling"),
        ("2022-01-01", "1800-01-01", "before_date_floor"),
        ("2200-01-01", "1800-01-01", "before_date_floor"),
    ],
)
def test_swapped_row_outside_limits_is_rejected(start, end, reason):
    cleaner, episodes = _clean_with_swap(start, end)
    assert episodes.data["id"].tolist() == [2]
    assert cleaner.rejected["_rejection_reason"].tolist() == [reason]
    assert cleaner.modified.empty


def test_swapped_row_inside_limits_is_kept():
    cleaner, episodes = _clean_with_swap("2022-01-09", "2022-01-01")
    row = episodes.data.set_index("id").loc[1]
    assert row["start"] == pd.Timestamp("2022-01-01")
    assert row["end"] == pd.Timestamp("2022-01-09")
    assert cleaner.rejected.empty
    assert len(cleaner.modified) == 1
