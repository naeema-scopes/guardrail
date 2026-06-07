"""Secrets detection analyzer for Guardrail."""

from __future__ import annotations

import re
from pathlib import Path

from guardrail.analyzers.base import BaseAnalyzer
from guardrail.models import FileChange, Issue, Severity

# Regex patterns for secret detection
SECRET_PATTERNS = [
    {
        "name": "AWS Access Key",
        "pattern": re.compile(r"(?<![A-Z0-9])(AKIA[0-9A-Z]{16})(?![A-Z0-9])"),
        "title": "Hardcoded AWS Access Key detected",
        "explanation": "AWS access keys should never be committed to source code. "
        "They can be used to access your AWS resources.",
    },
    {
        "name": "AWS Secret Key Assignment",
        "pattern": re.compile(
            r"""(?:aws_secret_access_key|aws_secret_key|secret_key)\s*[=:]\s*["']([A-Za-z0-9/+=]{40})["']""",
            re.IGNORECASE,
        ),
        "title": "Hardcoded AWS Secret Key detected",
        "explanation": "AWS secret keys must be stored securely, not in source code.",
    },
    {
        "name": "API Key Assignment",
        "pattern": re.compile(
            r"""(?:api_key|apikey|api_secret|secret_key)\s*[=:]\s*["'](sk-[A-Za-z0-9\-_]{20,}|ghp_[A-Za-z0-9]{36,}|[A-Za-z0-9]{32,})["']""",
            re.IGNORECASE,
        ),
        "title": "Hardcoded API key detected",
        "explanation": "API keys should be loaded from environment variables or a secrets manager.",
    },
    {
        "name": "Password Assignment",
        "pattern": re.compile(
            r"""(?:password|passwd|pwd)\s*[=:]\s*["']([^"']{4,})["']""",
            re.IGNORECASE,
        ),
        "title": "Hardcoded password detected",
        "explanation": "Passwords should never be hardcoded. Use environment variables or a secrets manager.",
    },
    {
        "name": "Private Key",
        "pattern": re.compile(r"-----BEGIN (?:RSA |DSA |EC )?PRIVATE KEY-----"),
        "title": "Private key detected in source code",
        "explanation": "Private keys should never be committed to version control.",
    },
    {
        "name": "Connection String with Credentials",
        "pattern": re.compile(
            r"""(?:mongodb|postgres|mysql|redis)://[^:]+:[^@]+@""",
            re.IGNORECASE,
        ),
        "title": "Connection string with credentials detected",
        "explanation": "Database connection strings with passwords should use environment variables.",
    },
    {
        "name": "Generic Secret Token",
        "pattern": re.compile(
            r"""(?:token|secret)\s*[=:]\s*["']([A-Za-z0-9_\-]{20,})["']""",
            re.IGNORECASE,
        ),
        "title": "Potential secret token detected",
        "explanation": "Secret tokens should be loaded from environment variables.",
    },
]

# Patterns that indicate safe usage (not a hardcoded secret)
SAFE_PATTERNS = [
    re.compile(r"""os\.environ\["""),
    re.compile(r"""os\.environ\.get\("""),
    re.compile(r"""os\.getenv\("""),
    re.compile(r"""environ\["""),
    re.compile(r"""settings\."""),
    re.compile(r"""config\."""),
    re.compile(r"""\.env"""),
    re.compile(r"""(?:^|\s)(?:placeholder|dummy|fake|mock|sample)(?:\s|$)""", re.IGNORECASE),
]


def _is_test_file(file_path: str) -> bool:
    """Check if a file is a test file."""
    path = Path(file_path)
    name = path.name.lower()
    parts = [p.lower() for p in path.parts]
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or "tests" in parts
        or "test" in parts
        or "fixtures" in parts
        or "conftest" in name
    )


def _is_safe_line(line: str) -> bool:
    """Check if a line uses safe patterns (env vars, config, etc.)."""
    return any(p.search(line) for p in SAFE_PATTERNS)


class SecretsAnalyzer(BaseAnalyzer):
    """Detects hardcoded secrets in code changes."""

    def analyze(self, file_change: FileChange) -> list[Issue]:
        """Analyze file change for hardcoded secrets."""
        issues: list[Issue] = []

        # Skip test files
        if _is_test_file(file_change.file_path):
            return issues

        # Only scan added lines
        diff_lines = file_change.diff_text.splitlines()
        added_content: list[tuple[int, str]] = []
        has_hunk_headers = any(line.startswith("@@") for line in diff_lines)
        line_num = 0

        if has_hunk_headers:
            for line in diff_lines:
                if line.startswith("@@"):
                    parts = line.split()
                    for part in parts:
                        if part.startswith("+") and part != "+++":
                            try:
                                line_num = int(part.split(",")[0][1:]) - 1
                            except (ValueError, IndexError):
                                pass
                    continue
                if line.startswith("+") and not line.startswith("+++"):
                    line_num += 1
                    added_content.append((line_num, line[1:]))
                elif not line.startswith("-"):
                    line_num += 1
        else:
            # Simple diff format: lines starting with + are additions
            for i, line in enumerate(diff_lines, 1):
                if line.startswith("+"):
                    added_content.append((i, line[1:]))
                else:
                    added_content.append((i, line))

        for line_number, line_text in added_content:
            # Skip safe patterns
            if _is_safe_line(line_text):
                continue

            for secret_pattern in SECRET_PATTERNS:
                if secret_pattern["pattern"].search(line_text):
                    # Use file_change.added_lines for line number if available
                    actual_line = line_number
                    if file_change.added_lines and line_number <= len(file_change.added_lines):
                        actual_line = line_number

                    issues.append(
                        Issue(
                            file_path=file_change.file_path,
                            line_start=actual_line,
                            line_end=actual_line,
                            severity=Severity.critical,
                            category="secrets",
                            title=secret_pattern["title"],
                            explanation=secret_pattern["explanation"],
                            suggested_fix="Use environment variables or a secrets manager instead of hardcoding sensitive values.",
                            code_snippet=line_text.strip(),
                        )
                    )
                    break  # One match per line is enough

        return issues
