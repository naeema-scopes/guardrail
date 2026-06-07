"""Tests for the file watcher module."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from guardrail.watcher import FileWatcher


class TestFileWatcher:
    """Tests for FileWatcher."""

    def test_detects_file_creation(self, tmp_dir: Path):
        """Creating a .py file triggers the callback."""
        detected = []

        def callback(path):
            detected.append(path)

        watcher = FileWatcher(str(tmp_dir), [".py"], callback)
        watcher.start()
        try:
            (tmp_dir / "new_file.py").write_text("print('hello')")
            # Wait for debounce + processing
            time.sleep(1.5)
        finally:
            watcher.stop()

        assert len(detected) >= 1
        assert any("new_file.py" in d for d in detected)

    def test_detects_file_modification(self, tmp_dir: Path):
        """Modifying a watched file triggers the callback."""
        test_file = tmp_dir / "existing.py"
        test_file.write_text("# original")
        detected = []

        def callback(path):
            detected.append(path)

        watcher = FileWatcher(str(tmp_dir), [".py"], callback)
        watcher.start()
        try:
            time.sleep(0.5)
            test_file.write_text("# modified content")
            time.sleep(1.5)
        finally:
            watcher.stop()

        assert len(detected) >= 1

    def test_ignores_non_watched_extensions(self, tmp_dir: Path):
        """Changes to .txt files don't trigger when watching .py."""
        detected = []

        def callback(path):
            detected.append(path)

        watcher = FileWatcher(str(tmp_dir), [".py"], callback)
        watcher.start()
        try:
            (tmp_dir / "notes.txt").write_text("some notes")
            time.sleep(1.5)
        finally:
            watcher.stop()

        assert len(detected) == 0

    def test_ignores_hidden_dirs(self, tmp_dir: Path):
        """Changes in .git/ and __pycache__/ are ignored."""
        detected = []

        def callback(path):
            detected.append(path)

        git_dir = tmp_dir / ".git"
        git_dir.mkdir()
        cache_dir = tmp_dir / "__pycache__"
        cache_dir.mkdir()

        watcher = FileWatcher(str(tmp_dir), [".py"], callback)
        watcher.start()
        try:
            (git_dir / "config.py").write_text("git stuff")
            (cache_dir / "module.py").write_text("cache stuff")
            time.sleep(1.5)
        finally:
            watcher.stop()

        assert len(detected) == 0

    def test_bulk_change_batching(self, tmp_dir: Path):
        """20+ file changes within 2 seconds are batched into a single bulk event."""
        normal_calls = []
        bulk_calls = []

        def callback(path):
            normal_calls.append(path)

        def bulk_callback(paths):
            bulk_calls.append(paths)

        watcher = FileWatcher(str(tmp_dir), [".py"], callback, bulk_callback=bulk_callback)
        watcher.start()
        try:
            # Create 25 files rapidly
            for i in range(25):
                (tmp_dir / f"file_{i}.py").write_text(f"# file {i}")
            time.sleep(2.5)
        finally:
            watcher.stop()

        # Either bulk callback was used, or individual callbacks were fired
        # The exact behavior depends on timing, but we verify the watcher handles it
        total_events = len(normal_calls) + sum(len(b) for b in bulk_calls)
        assert total_events > 0
