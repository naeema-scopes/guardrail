"""FastAPI server with WebSocket streaming for Guardrail."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from guardrail.models import Issue, SessionReport
from guardrail.session import Session

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections, supporting multiple simultaneous clients."""

    def __init__(self):
        self._connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        self._connections.add(websocket)
        logger.info("WebSocket client connected (%d total)", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection."""
        self._connections.discard(websocket)
        logger.info("WebSocket client disconnected (%d remaining)", len(self._connections))

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Broadcast a JSON message to all connected clients."""
        if not self._connections:
            return

        text = json.dumps(message, default=str)
        disconnected = set()

        for ws in self._connections:
            try:
                await ws.send_text(text)
            except Exception:
                disconnected.add(ws)

        for ws in disconnected:
            self._connections.discard(ws)


def create_app(session: Session | None = None) -> FastAPI:
    """Create and configure the FastAPI application.

    Args:
        session: Optional Session instance. Creates one if not provided.

    Returns:
        Configured FastAPI app.
    """
    app = FastAPI(title="Guardrail", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if session is None:
        session = Session()

    manager = ConnectionManager()
    event_queue: asyncio.Queue = asyncio.Queue()

    # Store references on app state for external access
    app.state.session = session
    app.state.manager = manager
    app.state.event_queue = event_queue

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/session")
    async def get_session():
        return session.get_summary().model_dump(mode="json")

    @app.post("/session/end")
    async def end_session():
        summary = session.get_summary()
        await manager.broadcast({"type": "summary", "data": summary.model_dump(mode="json")})
        return summary.model_dump(mode="json")

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        await manager.connect(websocket)
        try:
            while True:
                # Keep connection alive, receive any client messages
                await websocket.receive_text()
        except WebSocketDisconnect:
            manager.disconnect(websocket)

    return app
