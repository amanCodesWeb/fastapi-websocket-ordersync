"""
PostgreSQL LISTEN / NOTIFY background listener.

Runs an async loop that listens on the `order_changes` channel and
forwards every received payload to the WebSocket manager for broadcast.

The NOTIFY payload is sent by a database trigger defined in the Alembic
migration (or a raw SQL script). This decouples the broadcast mechanism
from the CRUD endpoints — any database change triggers a client update
regardless of its origin (API, direct SQL, admin panel, etc.).
"""

import asyncio
import json
import logging
from typing import Any

import asyncpg

from app.websocket_manager import manager

logger = logging.getLogger(__name__)

LISTEN_CHANNEL = "order_changes"
RECONNECT_DELAY = 3  # seconds


async def listen_for_order_changes(dsn: str) -> None:
    """
    Connect to PostgreSQL, LISTEN on the order_changes channel, and
    forward every notification to the WebSocket manager.

    Automatically reconnects on connection loss with a short delay.
    """
    while True:
        try:
            conn = await asyncpg.connect(dsn=dsn)
            await conn.add_listener(LISTEN_CHANNEL, _notification_handler)
            logger.info("Listening on PostgreSQL channel '%s'", LISTEN_CHANNEL)

            # Keep the connection alive — the listener runs in the event loop
            while True:
                await asyncio.sleep(30)

        except asyncio.CancelledError:
            logger.info("PostgreSQL listener cancelled")
            raise
        except Exception:
            logger.exception(
                "PostgreSQL listener disconnected; reconnecting in %ds",
                RECONNECT_DELAY,
            )
            await asyncio.sleep(RECONNECT_DELAY)


def _notification_handler(
    conn: asyncpg.Connection,
    pid: int,
    channel: str,
    payload: str,
) -> None:
    """
    Callback invoked by asyncpg when a NOTIFY is received.

    Runs inside the asyncpg event loop — schedules the broadcast
    on the main event loop so the WebSocket manager can send messages.
    """
    try:
        data: dict[str, Any] = json.loads(payload)
        asyncio.ensure_future(manager.broadcast(data))
        logger.debug("Broadcast from NOTIFY: %s", data.get("event", "unknown"))
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in NOTIFY payload: %s", payload)
