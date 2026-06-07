"""Git diff extraction for Guardrail using GitPython."""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from guardrail.models import FileChange

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 1_048_576  # 1MB


def _is_binary(file_path: str) -> bool:
    """Check if a file is binary by looking for null bytes in the first 8KB."""
    try:
        with open(file_path, "rb") as f:
            chunk = f.read(8192)
        return b"\x00" in chunk
    except (OSError, IOError):
        return False


def _parse_added_lines(diff_text: str) -> tuple[list[int], list[int]]:
    """Parse unified diff to extract added and removed line numbers."""
    added = []
    removed = []
    current_new_line = 0
    current_old_line = 0

    for line in diff_text.splitlines():
        if line.startswith("@@"):
            # Parse hunk header like @@ -1,3 +1,4 @@
            parts = line.split()
            for part in parts:
                if part.startswith("+") and "," in part:
                    current_new_line = int(part.split(",")[0][1:])
                elif part.startswith("+") and part[1:].isdigit():
                    current_new_line = int(part[1:])
                elif part.startswith("-") and "," in part:
                    current_old_line = int(part.split(",")[0][1:])
                elif part.startswith("-") and part[1:].isdigit():
                    current_old_line = int(part[1:])
        elif line.startswith("+") and not line.startswith("+++"):
            added.append(current_new_line)
            current_new_line += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed.append(current_old_line)
            current_old_line += 1
        else:
            current_new_line += 1
            current_old_line += 1

    return added, removed


class DiffExtractor:
    """Extracts diffs using GitPython."""

    def __init__(self, repo_dir: str):
        self.repo_dir = str(Path(repo_dir).resolve())
        self._repo = None

    def _get_repo(self):
        """Lazily initialize the git repo."""
        if self._repo is None:
            try:
                import git

                self._repo = git.Repo(self.repo_dir)
            except Exception:
                return None
        return self._repo

    def extract(self, file_path: str) -> Optional[FileChange]:
        """Extract diff for a file against HEAD.

        Returns None if:
        - Not in a git repo
        - File is binary
        - File exceeds 1MB
        """
        abs_path = os.path.join(self.repo_dir, file_path) if not os.path.isabs(file_path) else file_path

        # Check file size
        try:
            if os.path.getsize(abs_path) > MAX_FILE_SIZE:
                logger.info("Skipping large file: %s", file_path)
                return None
        except OSError:
            return None

        # Check if binary
        if _is_binary(abs_path):
            logger.info("Skipping binary file: %s", file_path)
            return None

        repo = self._get_repo()
        if repo is None:
            return self._extract_without_git(file_path, abs_path)

        # Determine relative path from repo root
        try:
            rel_path = os.path.relpath(abs_path, self.repo_dir)
        except ValueError:
            rel_path = file_path

        # Check if repo has any commits
        has_commits = True
        try:
            _ = repo.head.commit
        except (ValueError, TypeError):
            has_commits = False

        # Check if file is untracked
        untracked = repo.untracked_files
        if rel_path in untracked or not has_commits:
            return self._extract_new_file(rel_path, abs_path)

        # Get diff against HEAD
        try:
            diffs = repo.head.commit.diff(None, paths=[rel_path], create_patch=True)
            if not diffs:
                # File might be staged but not changed, or not tracked
                # Check index diff
                diffs = repo.index.diff(None, paths=[rel_path], create_patch=True)

            if not diffs:
                return None

            diff_obj = diffs[0]
            diff_text = diff_obj.diff
            if isinstance(diff_text, bytes):
                diff_text = diff_text.decode("utf-8", errors="replace")

            added, removed = _parse_added_lines(diff_text)

            return FileChange(
                file_path=rel_path,
                diff_text=diff_text,
                added_lines=added,
                removed_lines=removed,
                timestamp=datetime.now(),
            )
        except Exception as e:
            logger.warning("Error extracting diff for %s: %s", file_path, e)
            return None

    def _extract_new_file(self, rel_path: str, abs_path: str) -> Optional[FileChange]:
        """Extract 'diff' for a new/untracked file (entire content as added)."""
        try:
            with open(abs_path, "r", errors="replace") as f:
                content = f.read()

            lines = content.splitlines()
            diff_lines = [f"+{line}" for line in lines]
            diff_text = "\n".join(diff_lines)
            added_lines = list(range(1, len(lines) + 1))

            return FileChange(
                file_path=rel_path,
                diff_text=diff_text,
                added_lines=added_lines,
                removed_lines=[],
                timestamp=datetime.now(),
            )
        except Exception as e:
            logger.warning("Error reading new file %s: %s", rel_path, e)
            return None

    def _extract_without_git(self, file_path: str, abs_path: str) -> Optional[FileChange]:
        """Fallback: treat entire file as new when not in a git repo."""
        return self._extract_new_file(file_path, abs_path)
