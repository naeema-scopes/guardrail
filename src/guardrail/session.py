"""Session tracking and summary generation for Guardrail."""

from __future__ import annotations

from datetime import datetime

from guardrail.models import Issue, SessionReport, Severity


class Session:
    """Tracks issues and file changes during a coding session."""

    def __init__(self):
        self.start_time = datetime.now()
        self._issues: list[Issue] = []
        self._files_changed: set[str] = set()

    def add_issues(self, file_path: str, issues: list[Issue]) -> None:
        """Record issues found for a file.

        Args:
            file_path: Path to the file that was analyzed.
            issues: List of issues found in the file.
        """
        self._files_changed.add(file_path)
        self._issues.extend(issues)

    def get_summary(self) -> SessionReport:
        """Generate a session summary report.

        Returns:
            SessionReport with aggregated data.
        """
        total_issues: dict[str, int] = {}
        for severity in Severity:
            count = sum(1 for i in self._issues if i.severity == severity)
            if count > 0:
                total_issues[severity.value] = count

        return SessionReport(
            start_time=self.start_time,
            end_time=datetime.now(),
            files_changed=len(self._files_changed),
            total_issues=total_issues,
            issues=list(self._issues),
        )

    def reset(self) -> None:
        """Reset the session for a new tracking period."""
        self.start_time = datetime.now()
        self._issues.clear()
        self._files_changed.clear()
