"""LLM-powered semantic code review analyzer for Guardrail."""

from __future__ import annotations

import json
import logging
from typing import Optional

from guardrail.analyzers.base import BaseAnalyzer
from guardrail.models import FileChange, Issue, Severity

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a senior code reviewer. Analyze the following code diff and identify:
1. Architecture issues
2. Logic bugs
3. Redundancies
4. Security concerns
5. Performance issues

Respond with a JSON array of issues found. Each issue should have:
- "title": short description
- "explanation": detailed explanation
- "severity": one of "info", "warning", "error", "critical"
- "suggested_fix": how to fix it
- "line_start": approximate line number where the issue starts

If no issues are found, return an empty array: []
Respond ONLY with valid JSON, no markdown formatting."""


def _build_prompt(file_path: str, diff_text: str) -> str:
    """Build the analysis prompt for the LLM."""
    return f"""File: {file_path}

Diff:
```
{diff_text}
```

Analyze this code change and return issues as a JSON array."""


def _parse_severity(value: str) -> Severity:
    """Parse severity string to Severity enum."""
    try:
        return Severity(value.lower())
    except (ValueError, KeyError):
        return Severity.info


class LlmAnalyzer(BaseAnalyzer):
    """LLM-powered semantic code review analyzer."""

    def __init__(
        self,
        provider: str = "anthropic",
        api_key: str = "",
        enabled: bool = True,
        timeout: float = 30.0,
    ):
        self.provider = provider
        self.api_key = api_key
        self.enabled = enabled
        self.timeout = timeout

    def analyze(self, file_change: FileChange) -> list[Issue]:
        """Analyze file change using an LLM.

        Returns empty list if disabled or on any error.
        """
        if not self.enabled:
            return []

        if not self.api_key:
            logger.warning("LLM analysis skipped: no API key configured")
            return []

        prompt = _build_prompt(file_change.file_path, file_change.diff_text)

        try:
            response_text = self._call_llm(prompt)
            return self._parse_response(response_text, file_change.file_path)
        except Exception as e:
            logger.warning("LLM analysis failed: %s", e)
            return []

    def _call_llm(self, prompt: str) -> str:
        """Call the configured LLM provider."""
        if self.provider == "anthropic":
            return self._call_anthropic(prompt)
        elif self.provider == "openai":
            return self._call_openai(prompt)
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")

    def _call_anthropic(self, prompt: str) -> str:
        """Call Anthropic Claude API."""
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key, timeout=self.timeout)
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text

    def _call_openai(self, prompt: str) -> str:
        """Call OpenAI GPT API."""
        import openai

        client = openai.OpenAI(api_key=self.api_key, timeout=self.timeout)
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=2048,
        )
        return response.choices[0].message.content or "[]"

    def _parse_response(self, response_text: str, file_path: str) -> list[Issue]:
        """Parse structured JSON response from LLM into Issues."""
        issues: list[Issue] = []

        # Strip markdown code fences if present
        text = response_text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last lines (``` markers)
            lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines)

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM response as JSON")
            return issues

        if not isinstance(data, list):
            return issues

        for item in data:
            if not isinstance(item, dict):
                continue
            try:
                issues.append(
                    Issue(
                        file_path=file_path,
                        line_start=item.get("line_start", 1),
                        line_end=item.get("line_end"),
                        severity=_parse_severity(item.get("severity", "info")),
                        category="llm",
                        title=item.get("title", "LLM-detected issue"),
                        explanation=item.get("explanation", ""),
                        suggested_fix=item.get("suggested_fix", ""),
                        code_snippet=item.get("code_snippet", ""),
                    )
                )
            except Exception:
                continue

        return issues
