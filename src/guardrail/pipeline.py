"""Analysis pipeline orchestrating all analyzers for Guardrail."""

from __future__ import annotations

from typing import Callable, Optional

from guardrail.analyzers.base import BaseAnalyzer
from guardrail.models import FileChange, Issue


class AnalysisPipeline:
    """Orchestrates running multiple analyzers on file changes."""

    def __init__(
        self,
        analyzers: list[BaseAnalyzer],
        on_analyzer_complete: Optional[Callable[[str, list[Issue]], None]] = None,
    ):
        """Initialize the pipeline.

        Args:
            analyzers: List of analyzers to run.
            on_analyzer_complete: Optional callback called after each analyzer finishes.
                Called with (analyzer_name, issues_found).
        """
        self.analyzers = analyzers
        self.on_analyzer_complete = on_analyzer_complete

    def analyze(self, file_change: FileChange) -> list[Issue]:
        """Run all analyzers on a file change, deduplicate, and sort results.

        Args:
            file_change: The file change to analyze.

        Returns:
            Deduplicated and sorted list of issues.
        """
        all_issues: list[Issue] = []

        for analyzer in self.analyzers:
            analyzer_name = type(analyzer).__name__
            issues = analyzer.analyze(file_change)
            all_issues.extend(issues)

            if self.on_analyzer_complete:
                self.on_analyzer_complete(analyzer_name, issues)

        deduped = self._deduplicate(all_issues)
        return self._sort_by_severity(deduped)

    @staticmethod
    def _deduplicate(issues: list[Issue]) -> list[Issue]:
        """Deduplicate issues by (file_path, line_start, category).

        When duplicates are found, keeps the one with higher severity.
        """
        seen: dict[tuple[str, int, str], Issue] = {}

        for issue in issues:
            key = (issue.file_path, issue.line_start, issue.category)
            if key in seen:
                existing = seen[key]
                if issue.severity.rank > existing.severity.rank:
                    seen[key] = issue
            else:
                seen[key] = issue

        return list(seen.values())

    @staticmethod
    def _sort_by_severity(issues: list[Issue]) -> list[Issue]:
        """Sort issues by severity (critical first, then error, warning, info)."""
        return sorted(issues, key=lambda i: i.severity.rank, reverse=True)
