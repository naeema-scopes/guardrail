"""Anti-pattern and vulnerability detection analyzer for Guardrail."""

from __future__ import annotations

import re

from guardrail.analyzers.base import BaseAnalyzer
from guardrail.models import FileChange, Issue, Severity

# Anti-pattern definitions
ANTI_PATTERNS = [
    {
        "name": "bare_except",
        "pattern": re.compile(r"^\s*except\s*:\s*$"),
        "severity": Severity.warning,
        "title": "Bare except clause",
        "explanation": "Using a bare `except:` catches all exceptions including SystemExit and KeyboardInterrupt. "
        "This can hide bugs and make debugging difficult.",
        "suggested_fix": "Specify the exception type, e.g., `except Exception:` or a more specific exception.",
    },
    {
        "name": "todo_fixme",
        "pattern": re.compile(r"#\s*(TODO|FIXME|HACK|XXX)\b", re.IGNORECASE),
        "severity": Severity.info,
        "title": "TODO/FIXME comment found",
        "explanation": "A TODO or FIXME comment was left in the code. These should be tracked as issues.",
        "suggested_fix": "Create a ticket or issue to track this work, then remove or reference the ticket in the comment.",
    },
    {
        "name": "debug_print",
        "pattern": re.compile(r"^\s*print\s*\("),
        "severity": Severity.info,
        "title": "Debug print statement",
        "explanation": "Print statements may have been left in for debugging. Consider using proper logging instead.",
        "suggested_fix": "Replace with `logging.debug()` or `logging.info()` or remove if no longer needed.",
    },
    {
        "name": "debug_console_log",
        "pattern": re.compile(r"^\s*console\.log\s*\("),
        "severity": Severity.info,
        "title": "Debug console.log statement",
        "explanation": "console.log statements may have been left in for debugging.",
        "suggested_fix": "Remove or replace with a proper logging framework.",
    },
    {
        "name": "debugger_statement",
        "pattern": re.compile(r"^\s*debugger\s*;?\s*$"),
        "severity": Severity.warning,
        "title": "Debugger statement found",
        "explanation": "A debugger statement was left in the code. This will pause execution in development tools.",
        "suggested_fix": "Remove the debugger statement before committing.",
    },
    {
        "name": "sql_string_formatting",
        "pattern": re.compile(
            r"""(?:execute|cursor\.execute|query)\s*\(\s*f["']|"""
            r"""(?:execute|cursor\.execute|query)\s*\(.*\.format\s*\(""",
            re.IGNORECASE,
        ),
        "severity": Severity.error,
        "title": "SQL string formatting detected (potential SQL injection)",
        "explanation": "Using f-strings or .format() to build SQL queries is vulnerable to SQL injection attacks.",
        "suggested_fix": "Use parameterized queries with placeholders, e.g., `cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))`.",
    },
]


def _count_function_lines(diff_text: str) -> list[tuple[int, int, str]]:
    """Detect large functions (50+ lines) in the diff.

    Returns list of (line_start, line_count, function_name).
    """
    results = []
    func_pattern = re.compile(r"^\s*(?:def |function |async function |const \w+ = (?:async )?\()")

    lines = diff_text.splitlines()
    added_lines = []
    line_num = 0

    for line in lines:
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
            added_lines.append((line_num, line[1:]))
        elif not line.startswith("-"):
            line_num += 1

    # Track function definitions and their length
    current_func = None
    func_start = 0
    func_lines = 0

    for line_number, text in added_lines:
        if func_pattern.search(text):
            # Save previous function if it was large
            if current_func and func_lines >= 50:
                results.append((func_start, func_lines, current_func))
            # Start tracking new function
            match = re.search(r"(?:def |function |async function )(\w+)", text)
            current_func = match.group(1) if match else "anonymous"
            func_start = line_number
            func_lines = 1
        elif current_func:
            func_lines += 1

    # Check last function
    if current_func and func_lines >= 50:
        results.append((func_start, func_lines, current_func))

    return results


class PatternAnalyzer(BaseAnalyzer):
    """Detects anti-patterns and vulnerabilities in code changes."""

    def analyze(self, file_change: FileChange) -> list[Issue]:
        """Analyze file change for anti-patterns."""
        issues: list[Issue] = []

        # Parse added lines from diff
        diff_lines = file_change.diff_text.splitlines()
        line_num = 0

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
                line_text = line[1:]  # Strip the leading +

                for pattern_def in ANTI_PATTERNS:
                    if pattern_def["pattern"].search(line_text):
                        issues.append(
                            Issue(
                                file_path=file_change.file_path,
                                line_start=line_num,
                                line_end=line_num,
                                severity=pattern_def["severity"],
                                category="pattern",
                                title=pattern_def["title"],
                                explanation=pattern_def["explanation"],
                                suggested_fix=pattern_def["suggested_fix"],
                                code_snippet=line_text.strip(),
                            )
                        )
            elif not line.startswith("-"):
                line_num += 1

        # Check for large functions
        large_funcs = _count_function_lines(file_change.diff_text)
        for func_start, func_lines, func_name in large_funcs:
            issues.append(
                Issue(
                    file_path=file_change.file_path,
                    line_start=func_start,
                    line_end=func_start + func_lines,
                    severity=Severity.warning,
                    category="pattern",
                    title=f"Large function detected: {func_name} ({func_lines} lines)",
                    explanation="Functions with more than 50 lines are harder to understand, test, and maintain.",
                    suggested_fix="Consider breaking this function into smaller, focused helper functions.",
                    code_snippet=f"def {func_name}(...): # {func_lines} lines",
                )
            )

        return issues
