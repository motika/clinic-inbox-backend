"""
In-process WebSocket connection manager.

Trade-off: works for a single-server prototype. A production deployment
with multiple workers would replace this with a Redis pub/sub fan-out.
"""
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.append(websocket)
        logger.debug("WS connected — total connections: %d", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.remove(websocket)
        logger.debug("WS disconnected — total connections: %d", len(self._connections))

    async def broadcast(self, payload: dict[str, Any]) -> None:
        """Send a JSON payload to all connected clients, pruning dead connections."""
        dead: list[WebSocket] = []
        for ws in self._connections:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.remove(ws)
            logger.warning("Removed dead WebSocket connection.")

    @property
    def connection_count(self) -> int:
        return len(self._connections)


# Singleton used across the application
manager = ConnectionManager()
