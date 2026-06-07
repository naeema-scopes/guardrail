"""Tests for the LLM-powered analyzer (mocked)."""

from __future__ import annotations

import json
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from guardrail.analyzers.llm import LlmAnalyzer, _build_prompt
from guardrail.models import FileChange, Severity


def _make_change() -> FileChange:
    """Create a sample FileChange."""
    return FileChange(
        file_path="app.py",
        diff_text='+def calculate(x):\n+    return x / 0\n',
        added_lines=[1, 2],
        removed_lines=[],
        timestamp=datetime.now(),
    )


class TestLlmAnalyzer:
    """Tests for LlmAnalyzer."""

    def test_sends_diff_to_llm(self):
        """Verifies prompt includes file path and diff content."""
        change = _make_change()
        prompt = _build_prompt(change.file_path, change.diff_text)
        assert "app.py" in prompt
        assert "return x / 0" in prompt

    def test_parses_llm_response(self):
        """Correctly extracts structured issues from LLM JSON output."""
        analyzer = LlmAnalyzer(provider="anthropic", api_key="test-key", enabled=True)

        mock_response = json.dumps([
            {
                "title": "Division by zero",
                "explanation": "This will raise a ZeroDivisionError at runtime.",
                "severity": "error",
                "suggested_fix": "Add a check for zero before dividing.",
                "line_start": 2,
            }
        ])

        with patch.object(analyzer, "_call_llm", return_value=mock_response):
            change = _make_change()
            issues = analyzer.analyze(change)

        assert len(issues) == 1
        assert issues[0].title == "Division by zero"
        assert issues[0].severity == Severity.error
        assert issues[0].category == "llm"
        assert issues[0].file_path == "app.py"

    def test_handles_api_error(self):
        """Returns empty list on API failure, doesn't crash."""
        analyzer = LlmAnalyzer(provider="anthropic", api_key="test-key", enabled=True)

        with patch.object(analyzer, "_call_llm", side_effect=Exception("API timeout")):
            change = _make_change()
            issues = analyzer.analyze(change)

        assert issues == []

    def test_respects_no_llm_flag(self):
        """Returns empty list when disabled."""
        analyzer = LlmAnalyzer(provider="anthropic", api_key="test-key", enabled=False)
        change = _make_change()
        issues = analyzer.analyze(change)
        assert issues == []
