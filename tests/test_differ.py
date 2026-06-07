"""Tests for the git diff extraction module."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from guardrail.differ import DiffExtractor


def _init_git_repo(path: Path) -> None:
    """Initialize a git repo with an initial commit."""
    subprocess.run(["git", "init"], cwd=str(path), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=str(path), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=str(path), capture_output=True, check=True)
    # Create initial commit
    readme = path / "README.md"
    readme.write_text("# Test repo\n")
    subprocess.run(["git", "add", "."], cwd=str(path), capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=str(path), capture_output=True, check=True)


class TestDiffExtractor:
    """Tests for DiffExtractor."""

    def test_extract_diff_modified(self, tmp_dir: Path):
        """Returns diff text for a modified tracked file."""
        _init_git_repo(tmp_dir)

        # Create and commit a file
        test_file = tmp_dir / "app.py"
        test_file.write_text("def hello():\n    return 'hello'\n")
        subprocess.run(["git", "add", "app.py"], cwd=str(tmp_dir), capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "add app"], cwd=str(tmp_dir), capture_output=True, check=True)

        # Modify the file
        test_file.write_text("def hello():\n    return 'world'\n")

        extractor = DiffExtractor(str(tmp_dir))
        result = extractor.extract("app.py")

        assert result is not None
        assert result.file_path == "app.py"
        assert len(result.diff_text) > 0

    def test_extract_diff_new_file(self, tmp_dir: Path):
        """Handles untracked new files (full content as diff)."""
        _init_git_repo(tmp_dir)

        new_file = tmp_dir / "new_module.py"
        new_file.write_text("x = 1\ny = 2\n")

        extractor = DiffExtractor(str(tmp_dir))
        result = extractor.extract("new_module.py")

        assert result is not None
        assert result.file_path == "new_module.py"
        assert len(result.added_lines) == 2
        assert "+x = 1" in result.diff_text

    def test_extract_added_lines(self, tmp_dir: Path):
        """Correctly identifies which lines were added."""
        _init_git_repo(tmp_dir)

        new_file = tmp_dir / "lines.py"
        new_file.write_text("line1\nline2\nline3\n")

        extractor = DiffExtractor(str(tmp_dir))
        result = extractor.extract("lines.py")

        assert result is not None
        assert 1 in result.added_lines
        assert 2 in result.added_lines
        assert 3 in result.added_lines

    def test_no_git_repo(self, tmp_dir: Path):
        """Gracefully handles directories without .git."""
        test_file = tmp_dir / "standalone.py"
        test_file.write_text("x = 42\n")

        extractor = DiffExtractor(str(tmp_dir))
        result = extractor.extract("standalone.py")

        # Should still return something (treats as new file)
        assert result is not None
        assert len(result.added_lines) > 0

    def test_empty_repo_no_commits(self, tmp_dir: Path):
        """Handles repos with zero commits (no HEAD) gracefully."""
        subprocess.run(["git", "init"], cwd=str(tmp_dir), capture_output=True, check=True)
        subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=str(tmp_dir), capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=str(tmp_dir), capture_output=True)

        test_file = tmp_dir / "first.py"
        test_file.write_text("print('first')\n")

        extractor = DiffExtractor(str(tmp_dir))
        result = extractor.extract("first.py")

        assert result is not None
        assert len(result.added_lines) > 0

    def test_skip_binary_file(self, tmp_dir: Path):
        """Binary files are skipped and return None."""
        _init_git_repo(tmp_dir)

        binary_file = tmp_dir / "image.py"
        binary_file.write_bytes(b"\x00\x01\x02\x03\xff\xfe" * 100)

        extractor = DiffExtractor(str(tmp_dir))
        result = extractor.extract("image.py")

        assert result is None

    def test_skip_large_file(self, tmp_dir: Path):
        """Files larger than 1MB are skipped and return None."""
        _init_git_repo(tmp_dir)

        large_file = tmp_dir / "huge.py"
        large_file.write_text("x = 1\n" * 300_000)  # ~1.8MB

        extractor = DiffExtractor(str(tmp_dir))
        result = extractor.extract("huge.py")

        assert result is None
