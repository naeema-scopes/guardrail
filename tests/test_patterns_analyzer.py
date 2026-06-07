"""Tests for the anti-pattern detection analyzer."""

from __future__ import annotations

from datetime import datetime

import pytest

from guardrail.analyzers.patterns import PatternAnalyzer
from guardrail.models import FileChange, Severity


def _make_change(diff_text: str) -> FileChange:
    """Helper to create a FileChange with diff text."""
    return FileChange(
        file_path="app.py",
        diff_text=diff_text,
        added_lines=list(range(1, len(diff_text.splitlines()) + 1)),
        removed_lines=[],
        timestamp=datetime.now(),
    )


class TestPatternAnalyzer:
    """Tests for PatternAnalyzer."""

    def test_detects_bare_except(self):
        """Detects `except:` without exception type."""
        analyzer = PatternAnalyzer()
        change = _make_change("+try:\n+    pass\n+except:\n+    pass")
        issues = analyzer.analyze(change)
        matched = [i for i in issues if "bare except" in i.title.lower()]
        assert len(matched) >= 1
        assert matched[0].severity == Severity.warning

    def test_detects_todo_fixme(self):
        """Detects TODO/FIXME left in code."""
        analyzer = PatternAnalyzer()
        change = _make_change("+# TODO: fix this later")
        issues = analyzer.analyze(change)
        matched = [i for i in issues if "todo" in i.title.lower()]
        assert len(matched) >= 1

    def test_detects_debug_statements(self):
        """Detects print(), console.log(), debugger."""
        analyzer = PatternAnalyzer()

        # Python print
        change = _make_change('+print("debug value:", x)')
        issues = analyzer.analyze(change)
        print_issues = [i for i in issues if "print" in i.title.lower() or "debug" in i.title.lower()]
        assert len(print_issues) >= 1

        # JavaScript console.log
        change = _make_change('+console.log("test")')
        issues = analyzer.analyze(change)
        log_issues = [i for i in issues if "console" in i.title.lower() or "debug" in i.title.lower()]
        assert len(log_issues) >= 1

    def test_detects_sql_string_formatting(self):
        """Detects f-string or .format() in SQL queries."""
        analyzer = PatternAnalyzer()
        change = _make_change('+cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")')
        issues = analyzer.analyze(change)
        sql_issues = [i for i in issues if "sql" in i.title.lower()]
        assert len(sql_issues) >= 1
        assert sql_issues[0].severity == Severity.error

    def test_detects_large_function(self):
        """Detects function with 50+ lines."""
        analyzer = PatternAnalyzer()
        lines = ["+def big_function():"]
        for i in range(55):
            lines.append(f"+    x_{i} = {i}")
        change = _make_change("\n".join(lines))
        issues = analyzer.analyze(change)
        large_func_issues = [i for i in issues if "large function" in i.title.lower()]
        assert len(large_func_issues) >= 1
