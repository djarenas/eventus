"""Shared fixtures for the semantics tests."""
from __future__ import annotations

import pytest


@pytest.fixture
def write_yaml(tmp_path):
    """Write text to a YAML file and return its path."""
    def _write(text):
        path = tmp_path / "semantics.yaml"
        path.write_text(text)
        return path
    return _write
