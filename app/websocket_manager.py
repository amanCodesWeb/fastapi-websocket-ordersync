"""
WebSocket connection manager.

Maintains a set of active connections and provides a method to broadcast
JSON-serialised events to all connected clients concurrently.
"""

import json
import logging
from asyncio import Queue
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """
    Manages WebSocket connections for real-time order updates.

    Each connection is registered on connect and removed on disconnect.
    Broadcast delivers the same event to every open connection; slow
    or broken connections are cleaned up with a best-effort approach.
    """

    def __init__(self) -> None:
        self._connections: dict[int, WebSocket] = {}
        self._event_queue: Queue[dict[str, Any]] = Queue()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept a new WebSocket handshake and register the client."""
        await websocket.accept()
        self._connections[id(websocket)] = websocket
        logger.info("WebSocket client connected  (%d total)", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a client from the connection pool."""
        self._connections.pop(id(websocket), None)
        logger.info("WebSocket client disconnected  (%d remaining)", len(self._connections))

    async def broadcast(self, payload: dict[str, Any]) -> None:
        """
        Send a JSON payload to every connected WebSocket client.

        Stale connections that raise an exception are removed silently.
        """
        dead: list[int] = []
        message = json.dumps(payload, default=str)
        for cid, ws in self._connections.items():
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(cid)

        for cid in dead:
            self._connections.pop(cid, None)

        if dead:
            logger.warning("Cleaned up %d stale WebSocket connections", len(dead))

    @property
    def active_connections(self) -> int:
        """Number of currently connected WebSocket clients."""
        return len(self._connections)


# Singleton shared across the application
manager = WebSocketManager()
