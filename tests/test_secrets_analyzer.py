"""Tests for the secrets detection analyzer."""

from __future__ import annotations

from datetime import datetime

import pytest

from guardrail.analyzers.secrets import SecretsAnalyzer
from guardrail.models import FileChange, Severity


def _make_change(file_path: str, diff_text: str, added_lines: list[int] | None = None) -> FileChange:
    """Helper to create a FileChange with diff text."""
    if added_lines is None:
        added_lines = list(range(1, len(diff_text.splitlines()) + 1))
    return FileChange(
        file_path=file_path,
        diff_text=diff_text,
        added_lines=added_lines,
        removed_lines=[],
        timestamp=datetime.now(),
    )


class TestSecretsAnalyzer:
    """Tests for SecretsAnalyzer."""

    def test_detects_aws_key(self):
        """Finds AWS access key patterns."""
        analyzer = SecretsAnalyzer()
        change = _make_change(
            "config.py",
            '+aws_key = "AKIAIOSFODNN7EXAMPLE"',
            [1],
        )
        issues = analyzer.analyze(change)
        assert len(issues) >= 1
        assert issues[0].severity == Severity.critical
        assert issues[0].category == "secrets"

    def test_detects_api_key_assignment(self):
        """Finds api_key = 'sk-...' patterns."""
        analyzer = SecretsAnalyzer()
        change = _make_change(
            "app.py",
            '+api_key = "sk-proj-1234567890abcdefghijklmnop"',
            [1],
        )
        issues = analyzer.analyze(change)
        assert len(issues) >= 1
        assert issues[0].severity == Severity.critical

    def test_detects_password_in_code(self):
        """Finds hardcoded passwords."""
        analyzer = SecretsAnalyzer()
        change = _make_change(
            "db.py",
            '+password = "super_secret_123"',
            [1],
        )
        issues = analyzer.analyze(change)
        assert len(issues) >= 1
        assert "password" in issues[0].title.lower() or "secret" in issues[0].title.lower()

    def test_ignores_env_references(self):
        """os.environ['KEY'] is not flagged."""
        analyzer = SecretsAnalyzer()
        change = _make_change(
            "config.py",
            '+api_key = os.environ["API_KEY"]',
            [1],
        )
        issues = analyzer.analyze(change)
        assert len(issues) == 0

    def test_ignores_test_files(self):
        """Dummy keys in test fixtures are not flagged."""
        analyzer = SecretsAnalyzer()
        change = _make_change(
            "tests/test_auth.py",
            '+api_key = "sk-test1234567890abcdefghijklmnop"',
            [1],
        )
        issues = analyzer.analyze(change)
        assert len(issues) == 0
