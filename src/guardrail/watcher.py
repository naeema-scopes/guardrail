"""File system watcher for Guardrail using watchdog."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

logger = logging.getLogger(__name__)

IGNORED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".eggs", ".pytest_cache"}

# Debounce window in seconds
DEBOUNCE_SECONDS = 0.5

# Bulk change detection
BULK_THRESHOLD = 20
BULK_WINDOW_SECONDS = 2.0


class _DebouncedHandler(FileSystemEventHandler):
    """Watchdog event handler with debouncing and bulk change detection."""

    def __init__(
        self,
        callback: Callable[[str], None],
        bulk_callback: Optional[Callable[[list[str]], None]],
        extensions: list[str],
    ):
        super().__init__()
        self.callback = callback
        self.bulk_callback = bulk_callback
        self.extensions = extensions
        self._pending: dict[str, float] = {}
        self._lock = threading.Lock()
        self._timer: Optional[threading.Timer] = None
        # Bulk change tracking
        self._recent_events: list[tuple[str, float]] = []

    def _should_ignore(self, path: str) -> bool:
        """Check if a path should be ignored."""
        parts = Path(path).parts
        for part in parts:
            if part in IGNORED_DIRS:
                return True
            # Also ignore hidden directories (starting with .)
            if part.startswith(".") and part != ".":
                if part not in (".guardrail.yml",):
                    return True
        return False

    def _has_watched_extension(self, path: str) -> bool:
        """Check if file has a watched extension."""
        return any(path.endswith(ext) for ext in self.extensions)

    def on_any_event(self, event: FileSystemEvent) -> None:
        """Handle any file system event."""
        if event.is_directory:
            return

        src_path = event.src_path
        if self._should_ignore(src_path):
            return

        if not self._has_watched_extension(src_path):
            return

        now = time.time()
        with self._lock:
            self._pending[src_path] = now
            self._recent_events.append((src_path, now))
            # Clean old events outside the bulk window
            cutoff = now - BULK_WINDOW_SECONDS
            self._recent_events = [(p, t) for p, t in self._recent_events if t >= cutoff]

            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(DEBOUNCE_SECONDS, self._flush)
            self._timer.daemon = True
            self._timer.start()

    def _flush(self) -> None:
        """Flush pending events after debounce period."""
        with self._lock:
            pending = dict(self._pending)
            self._pending.clear()

            # Check for bulk changes
            now = time.time()
            cutoff = now - BULK_WINDOW_SECONDS
            recent_unique = set(p for p, t in self._recent_events if t >= cutoff)

            if len(recent_unique) >= BULK_THRESHOLD:
                files = list(pending.keys())
                logger.warning(
                    "Bulk change detected (%d files), running static analysis only.",
                    len(files),
                )
                if self.bulk_callback:
                    self.bulk_callback(files)
                else:
                    for file_path in files:
                        self.callback(file_path)
                self._recent_events.clear()
                return

        for file_path in pending:
            self.callback(file_path)


class FileWatcher:
    """Watches a directory for file changes using watchdog."""

    def __init__(
        self,
        directory: str,
        extensions: list[str],
        callback: Callable[[str], None],
        bulk_callback: Optional[Callable[[list[str]], None]] = None,
    ):
        self.directory = str(Path(directory).resolve())
        self.extensions = extensions
        self.callback = callback
        self.bulk_callback = bulk_callback
        self._observer = Observer()
        self._handler = _DebouncedHandler(callback, bulk_callback, extensions)

    def start(self) -> None:
        """Start watching the directory."""
        self._observer.schedule(self._handler, self.directory, recursive=True)
        self._observer.start()

    def stop(self) -> None:
        """Stop watching the directory."""
        self._observer.stop()
        self._observer.join(timeout=5)
