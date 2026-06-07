"""Configuration management for Guardrail."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class GuardrailSettings(BaseSettings):
    """Settings loaded from environment variables and .env file."""

    llm_provider: str = Field(default="anthropic", description="LLM provider: anthropic or openai")
    llm_api_key: str = Field(default="", description="API key for the configured LLM provider")
    watched_extensions: str = Field(
        default=".py,.js,.ts,.jsx,.tsx",
        description="Comma-separated list of file extensions to watch",
    )
    port: int = Field(default=8000, description="Port for the dashboard server")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    def get_extensions(self) -> list[str]:
        """Return watched extensions as a list."""
        return [ext.strip() for ext in self.watched_extensions.split(",") if ext.strip()]


class ProjectConfig:
    """Per-project configuration loaded from .guardrail.yml."""

    def __init__(
        self,
        watched_extensions: Optional[list[str]] = None,
        ignored_paths: Optional[list[str]] = None,
        severity_overrides: Optional[dict[str, str]] = None,
    ):
        self.watched_extensions = watched_extensions or []
        self.ignored_paths = ignored_paths or []
        self.severity_overrides = severity_overrides or {}

    @classmethod
    def load(cls, project_dir: str) -> "ProjectConfig":
        """Load project config from .guardrail.yml if it exists."""
        config_path = Path(project_dir) / ".guardrail.yml"
        if not config_path.exists():
            return cls()

        with open(config_path) as f:
            data = yaml.safe_load(f) or {}

        return cls(
            watched_extensions=data.get("watched_extensions"),
            ignored_paths=data.get("ignored_paths"),
            severity_overrides=data.get("severity_overrides"),
        )


def load_config(
    project_dir: str = ".",
    extensions: Optional[str] = None,
    port: Optional[int] = None,
) -> GuardrailSettings:
    """Load configuration with priority: CLI flags > env vars > .guardrail.yml > defaults."""
    settings = GuardrailSettings()
    project_config = ProjectConfig.load(project_dir)

    # CLI flags override everything
    if extensions:
        settings.watched_extensions = extensions
    elif project_config.watched_extensions:
        settings.watched_extensions = ",".join(project_config.watched_extensions)

    if port:
        settings.port = port

    return settings
