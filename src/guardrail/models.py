"""Pydantic models for Guardrail."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Severity(str, Enum):
    """Issue severity levels."""

    info = "info"
    warning = "warning"
    error = "error"
    critical = "critical"

    @property
    def rank(self) -> int:
        """Numeric rank for sorting (higher = more severe)."""
        return {"info": 0, "warning": 1, "error": 2, "critical": 3}[self.value]


class Issue(BaseModel):
    """A code review issue found by an analyzer."""

    file_path: str
    line_start: int
    line_end: Optional[int] = None
    severity: Severity
    category: str  # "secrets", "pattern", "llm"
    title: str
    explanation: str
    suggested_fix: str = ""
    code_snippet: str = ""


class FileChange(BaseModel):
    """Represents a file change detected by the watcher."""

    file_path: str
    diff_text: str = ""
    added_lines: list[int] = Field(default_factory=list)
    removed_lines: list[int] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.now)


class SessionReport(BaseModel):
    """Summary report for a coding session."""

    start_time: datetime
    end_time: datetime
    files_changed: int
    total_issues: dict[str, int] = Field(default_factory=dict)  # severity -> count
    issues: list[Issue] = Field(default_factory=list)
