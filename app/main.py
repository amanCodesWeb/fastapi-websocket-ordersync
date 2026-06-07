"""
FastAPI application entry point.

Initialises the app, registers routers, serves static files, mounts
the WebSocket endpoint, and starts the PostgreSQL LISTEN/NOTIFY
background listener on startup.
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.database import DATABASE_URL, init_db
from app.listeners import listen_for_order_changes
from app.routers import notifications, orders, pages
from app.websocket_manager import manager

# ── Logging ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan ─────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Startup: create tables and launch the PostgreSQL LISTEN/NOTIFY listener.
    Shutdown: the listener task is cancelled automatically.
    """
    logger.info("Starting up — initialising database tables")
    await init_db()

    # Convert asyncpg DSN from SQLAlchemy-style URL
    pg_dsn = _build_asyncpg_dsn(DATABASE_URL)
    logger.info("Launching PostgreSQL LISTEN/NOTIFY listener on channel 'order_changes'")
    listener_task = asyncio.create_task(listen_for_order_changes(pg_dsn))

    yield

    logger.info("Shutting down — cancelling listener")
    listener_task.cancel()


def _build_asyncpg_dsn(sqlalchemy_url: str) -> str:
    """
    Convert SQLAlchemy async URL to asyncpg-native DSN.

    Example:
      postgresql+asyncpg://user:pass@host:port/db
      → postgresql://user:pass@host:port/db
    """
    return sqlalchemy_url.replace("+asyncpg", "")


# ── App Factory ──────────────────────────────────────────────────────
def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title="Real-Time Order Management System",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Static files (CSS, JS)
    static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    # Routers
    app.include_router(pages.router)
    app.include_router(orders.router)
    app.include_router(notifications.router)

    return app


# ── Application Instance ─────────────────────────────────────────────
app = create_app()


# ── WebSocket Endpoint ───────────────────────────────────────────────
@app.websocket("/ws/orders")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """
    WebSocket endpoint for real-time order updates.

    Clients connect here, register with the manager, and receive
    broadcast events whenever an order is created / updated / deleted.
    """
    await manager.connect(websocket)
    try:
        while True:
            # Keep the connection alive — await any client message
            # (we don't process client→server messages in this design)
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        logger.exception("WebSocket error")
        manager.disconnect(websocket)


# ── Entry Point (for `python app/main.py`) ─────────────────────────
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=bool(os.getenv("RELOAD", "true").lower() == "true"),
    )
