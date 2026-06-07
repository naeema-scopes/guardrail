"""Shared test fixtures for Guardrail tests."""

from __future__ import annotations

import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from guardrail.models import FileChange


@pytest.fixture
def tmp_dir():
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def sample_file_change():
    """Create a sample FileChange for testing."""
    return FileChange(
        file_path="test.py",
        diff_text='+ api_key = "sk-test123"\n+ print("hello")',
        added_lines=[1, 2],
        removed_lines=[],
        timestamp=datetime.now(),
    )
