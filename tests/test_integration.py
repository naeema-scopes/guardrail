"""Integration tests for Guardrail end-to-end flow."""

from __future__ import annotations

from datetime import datetime

import pytest

from guardrail.analyzers.patterns import PatternAnalyzer
from guardrail.analyzers.secrets import SecretsAnalyzer
from guardrail.differ import DiffExtractor
from guardrail.models import FileChange
from guardrail.pipeline import AnalysisPipeline
from guardrail.session import Session


class TestIntegrationFlow:
    """Tests for the end-to-end analysis flow (without server/websocket)."""

    def test_secret_detected_through_pipeline(self):
        """A file containing a secret is detected by the pipeline."""
        change = FileChange(
            file_path="config.py",
            diff_text='+AWS_SECRET_ACCESS_KEY = "AKIAIOSFODNN7EXAMPLE"',
            added_lines=[1],
            removed_lines=[],
            timestamp=datetime.now(),
        )

        pipeline = AnalysisPipeline([SecretsAnalyzer(), PatternAnalyzer()])
        issues = pipeline.analyze(change)

        secret_issues = [i for i in issues if i.category == "secrets"]
        assert len(secret_issues) >= 1
        assert secret_issues[0].severity.value == "critical"

    def test_pattern_detected_through_pipeline(self):
        """Anti-patterns are detected through the full pipeline."""
        change = FileChange(
            file_path="handler.py",
            diff_text="+try:\n+    do_something()\n+except:\n+    pass",
            added_lines=[1, 2, 3, 4],
            removed_lines=[],
            timestamp=datetime.now(),
        )

        pipeline = AnalysisPipeline([SecretsAnalyzer(), PatternAnalyzer()])
        issues = pipeline.analyze(change)

        pattern_issues = [i for i in issues if i.category == "pattern"]
        assert len(pattern_issues) >= 1

    def test_session_tracks_pipeline_results(self):
        """Session correctly tracks issues from the pipeline."""
        change = FileChange(
            file_path="app.py",
            diff_text='+password = "hunter2"\n+# TODO: fix this',
            added_lines=[1, 2],
            removed_lines=[],
            timestamp=datetime.now(),
        )

        pipeline = AnalysisPipeline([SecretsAnalyzer(), PatternAnalyzer()])
        issues = pipeline.analyze(change)

        session = Session()
        session.add_issues(change.file_path, issues)

        summary = session.get_summary()
        assert summary.files_changed == 1
        assert len(summary.issues) > 0

    def test_differ_feeds_pipeline(self, tmp_dir):
        """DiffExtractor output feeds correctly into the pipeline."""
        import subprocess

        # Set up a git repo
        subprocess.run(["git", "init"], cwd=str(tmp_dir), capture_output=True, check=True)
        subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=str(tmp_dir), capture_output=True)
        subprocess.run(["git", "config", "user.name", "T"], cwd=str(tmp_dir), capture_output=True)
        readme = tmp_dir / "README.md"
        readme.write_text("# Test\n")
        subprocess.run(["git", "add", "."], cwd=str(tmp_dir), capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=str(tmp_dir), capture_output=True, check=True)

        # Create a file with issues
        bad_file = tmp_dir / "bad.py"
        bad_file.write_text('password = "admin123"\n')

        extractor = DiffExtractor(str(tmp_dir))
        change = extractor.extract("bad.py")
        assert change is not None

        pipeline = AnalysisPipeline([SecretsAnalyzer(), PatternAnalyzer()])
        issues = pipeline.analyze(change)
        assert len(issues) > 0
