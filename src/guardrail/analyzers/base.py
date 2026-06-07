"""Base analyzer abstract class for Guardrail."""

from __future__ import annotations

from abc import ABC, abstractmethod

from guardrail.models import FileChange, Issue


class BaseAnalyzer(ABC):
    """Abstract base class for all code analyzers."""

    @abstractmethod
    def analyze(self, file_change: FileChange) -> list[Issue]:
        """Analyze a file change and return a list of issues found.

        Args:
            file_change: The file change to analyze.

        Returns:
            A list of Issue objects found during analysis.
        """
        ...
