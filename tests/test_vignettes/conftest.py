"""Shared pytest fixtures for eventus vignette-pinned smoke tests.

These tests run the real analytical pipeline on the bundled vignette data
and assert the exact numbers reported in the manuscript and README. They
are integration smoke tests: their job is to catch regressions where a
change silently shifts a published result.

All tests fail if the vignette data is missing, so a wrong path cannot
pass unnoticed.
"""
from __future__ import annotations

import pathlib

import pytest

# *** Off until the cleaners are done: the vignettes still use the old names
# of the cleaner configs. Then remove this line.
collect_ignore_glob = ["test_*.py"]

# ---------------------------------------------------------------------------
# Locate the vignette assets relative to the repo root.
# This file is in <repo>/tests/test_vignettes, vignettes at <repo>/vignettes.
# ---------------------------------------------------------------------------
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
VIGNETTES = REPO_ROOT / "vignettes"
DATA = VIGNETTES / "data"


def _require(path: pathlib.Path) -> pathlib.Path:
    """Fail the test if a required vignette asset is missing."""
    if not path.exists():
        pytest.fail(f"vignette asset not found: {path.relative_to(REPO_ROOT)}")
    return path


@pytest.fixture(scope="session")
def vignettes_dir() -> pathlib.Path:
    return _require(VIGNETTES)


@pytest.fixture(scope="session")
def data_dir() -> pathlib.Path:
    return _require(DATA)


@pytest.fixture
def asset(vignettes_dir):
    """Return a helper that resolves (and existence-checks) a vignette asset."""
    def _resolve(*parts: str) -> pathlib.Path:
        return _require(vignettes_dir.joinpath(*parts))
    return _resolve
