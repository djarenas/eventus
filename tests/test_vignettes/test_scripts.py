"""
Every vignette script runs, from the first line to the last.

The other tests in this folder check the numbers. This one catches what
they do not use: an old name in a YAML or in a script, or a plot that no
longer works.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

import pytest

import eventus

VIGNETTES = pathlib.Path(__file__).resolve().parents[2] / "vignettes"

# e.g. chapter_01_cleaning/run_vignette_01.py
SCRIPTS = sorted(
    path.relative_to(VIGNETTES).as_posix()
    for path in VIGNETTES.glob("chapter_*/run_*.py")
)


@pytest.fixture(scope="module")
def vignettes_copy(tmp_path_factory):
    """A copy of the vignettes, since the scripts save plots next to them."""
    copy = tmp_path_factory.mktemp("repo") / "vignettes"
    shutil.copytree(VIGNETTES, copy)
    return copy


def test_there_is_a_script_for_every_chapter():
    """If the folders are renamed, the test below would have none to run."""
    chapters = {script.split("/")[0] for script in SCRIPTS}
    assert len(chapters) == 10


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_script_runs(vignettes_copy, script):
    # with this eventus, even if another one is installed
    source = str(pathlib.Path(eventus.__file__).resolve().parents[1])
    result = subprocess.run(
        [sys.executable, str(vignettes_copy / script)],
        env={
            **os.environ,
            "PYTHONPATH": source,
            "MPLBACKEND": "Agg",  # draw the plots without a screen
            "PYTHONIOENCODING": "utf-8",
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
    )
    # the end of the error says what went wrong
    assert result.returncode == 0, result.stderr[-2000:]
