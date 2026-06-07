"""Tests for the analysis pipeline."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock

import pytest

from guardrail.analyzers.base import BaseAnalyzer
from guardrail.models import FileChange, Issue, Severity
from guardrail.pipeline import AnalysisPipeline


def _make_change() -> FileChange:
    """Create a sample FileChange."""
    return FileChange(
        file_path="app.py",
        diff_text="+x = 1",
        added_lines=[1],
        removed_lines=[],
        timestamp=datetime.now(),
    )


def _make_issue(
    line: int = 1,
    severity: Severity = Severity.warning,
    category: str = "pattern",
    title: str = "Test issue",
) -> Issue:
    """Create a test Issue."""
    return Issue(
        file_path="app.py",
        line_start=line,
        severity=severity,
        category=category,
        title=title,
        explanation="Test explanation",
    )


class MockAnalyzer(BaseAnalyzer):
    """Mock analyzer that returns predefined issues."""

    def __init__(self, issues: list[Issue]):
        self._issues = issues

    def analyze(self, file_change: FileChange) -> list[Issue]:
        return list(self._issues)


class TestAnalysisPipeline:
    """Tests for AnalysisPipeline."""

    def test_runs_all_analyzers(self):
        """Pipeline calls all configured analyzers."""
        a1 = MockAnalyzer([_make_issue(title="Issue A")])
        a2 = MockAnalyzer([_make_issue(line=2, title="Issue B")])
        a3 = MockAnalyzer([_make_issue(line=3, title="Issue C")])

        pipeline = AnalysisPipeline([a1, a2, a3])
        issues = pipeline.analyze(_make_change())

        titles = {i.title for i in issues}
        assert "Issue A" in titles
        assert "Issue B" in titles
        assert "Issue C" in titles

    def test_deduplicates_issues(self):
        """Same issue found by multiple analyzers is deduplicated."""
        issue = _make_issue(line=1, category="pattern", severity=Severity.warning)
        a1 = MockAnalyzer([issue])
        a2 = MockAnalyzer([issue])

        pipeline = AnalysisPipeline([a1, a2])
        issues = pipeline.analyze(_make_change())

        # Should deduplicate to 1
        pattern_issues = [i for i in issues if i.line_start == 1 and i.category == "pattern"]
        assert len(pattern_issues) == 1

    def test_dedup_keeps_higher_severity(self):
        """When deduplicating, the higher severity issue is kept."""
        low = _make_issue(line=1, category="pattern", severity=Severity.warning, title="Low")
        high = _make_issue(line=1, category="pattern", severity=Severity.critical, title="High")

        a1 = MockAnalyzer([low])
        a2 = MockAnalyzer([high])

        pipeline = AnalysisPipeline([a1, a2])
        issues = pipeline.analyze(_make_change())

        pattern_at_line_1 = [i for i in issues if i.line_start == 1 and i.category == "pattern"]
        assert len(pattern_at_line_1) == 1
        assert pattern_at_line_1[0].severity == Severity.critical

    def test_sorts_by_severity(self):
        """Critical first, then error, warning, info."""
        info = _make_issue(line=1, severity=Severity.info, category="a")
        warn = _make_issue(line=2, severity=Severity.warning, category="b")
        error = _make_issue(line=3, severity=Severity.error, category="c")
        critical = _make_issue(line=4, severity=Severity.critical, category="d")

        pipeline = AnalysisPipeline([MockAnalyzer([info, warn, error, critical])])
        issues = pipeline.analyze(_make_change())

        assert issues[0].severity == Severity.critical
        assert issues[1].severity == Severity.error
        assert issues[2].severity == Severity.warning
        assert issues[3].severity == Severity.info

    def test_skips_llm_when_disabled(self):
        """With LLM analyzer disabled, it returns no issues."""
        from guardrail.analyzers.llm import LlmAnalyzer

        static_analyzer = MockAnalyzer([_make_issue(title="Static issue")])
        llm_analyzer = LlmAnalyzer(provider="anthropic", api_key="key", enabled=False)

        pipeline = AnalysisPipeline([static_analyzer, llm_analyzer])
        issues = pipeline.analyze(_make_change())

        # Only static analyzer issues should be present
        assert len(issues) == 1
        assert issues[0].title == "Static issue"
