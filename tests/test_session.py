"""Tests for session tracking."""

from __future__ import annotations

import pytest

from guardrail.models import Issue, Severity
from guardrail.session import Session


def _make_issue(severity: Severity = Severity.warning, file_path: str = "app.py") -> Issue:
    """Create a test Issue."""
    return Issue(
        file_path=file_path,
        line_start=1,
        severity=severity,
        category="pattern",
        title="Test issue",
        explanation="Test explanation",
    )


class TestSession:
    """Tests for Session."""

    def test_tracks_issues(self):
        """Adding issues increments counts by severity."""
        session = Session()
        session.add_issues("app.py", [
            _make_issue(Severity.warning),
            _make_issue(Severity.critical),
            _make_issue(Severity.warning),
        ])

        summary = session.get_summary()
        assert summary.total_issues.get("warning", 0) == 2
        assert summary.total_issues.get("critical", 0) == 1

    def test_generates_summary(self):
        """Produces SessionReport with correct totals."""
        session = Session()
        session.add_issues("app.py", [_make_issue(Severity.error)])
        session.add_issues("utils.py", [_make_issue(Severity.info)])

        summary = session.get_summary()
        assert summary.files_changed == 2
        assert len(summary.issues) == 2
        assert summary.total_issues.get("error", 0) == 1
        assert summary.total_issues.get("info", 0) == 1

    def test_tracks_files_changed(self):
        """Unique file count is correct."""
        session = Session()
        session.add_issues("app.py", [_make_issue()])
        session.add_issues("app.py", [_make_issue()])  # Same file again
        session.add_issues("utils.py", [_make_issue()])

        summary = session.get_summary()
        assert summary.files_changed == 2  # 2 unique files

    def test_reset(self):
        """Reset clears all tracking data."""
        session = Session()
        session.add_issues("app.py", [_make_issue()])

        session.reset()
        summary = session.get_summary()
        assert summary.files_changed == 0
        assert len(summary.issues) == 0
