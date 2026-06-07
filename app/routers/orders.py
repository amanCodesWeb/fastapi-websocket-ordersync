"""
Order REST API router.

Provides CRUD + status-update endpoints. Each mutation notifies
PostgreSQL via LISTEN/NOTIFY (the DB trigger handles that side);
the CRUD endpoints themselves do NOT directly broadcast to clients,
keeping the architecture decoupled as specified.
"""

import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.order import (
    OrderCreate,
    OrderResponse,
    StatusUpdate,
    WebSocketEvent,
)
from app.services.order_service import OrderNotFoundError, OrderService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/orders", tags=["orders"])


def _notify_via_db(session: AsyncSession, payload: dict) -> None:
    """
    Fire a PostgreSQL NOTIFY on the 'order_changes' channel.

    This runs inside a session and piggybacks on the existing
    transaction. The NOTIFY is delivered when the transaction commits.
    """
    session.execute(
        text(f"SELECT pg_notify('order_changes', :payload)"),
        {"payload": json.dumps(payload, default=str)},
    )


@router.get("", response_model=list[OrderResponse])
async def list_orders(db: AsyncSession = Depends(get_db)) -> list[OrderResponse]:
    """Return all orders, newest first."""
    service = OrderService(db)
    return await service.get_all_orders()


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Return a single order by ID."""
    service = OrderService(db)
    try:
        return await service.get_order(order_id)
    except OrderNotFoundError:
        raise HTTPException(status_code=404, detail="Order not found")


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    data: OrderCreate,
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Create a new order."""
    service = OrderService(db)
    order = await service.create_order(data)
    _notify_via_db(
        db,
        WebSocketEvent(
            event="order_created",
            data=order,
        ).model_dump(),
    )
    return order


@router.put("/{order_id}", response_model=OrderResponse)
async def update_order(
    order_id: int,
    data: OrderCreate,
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Fully replace an order (all fields required)."""
    service = OrderService(db)
    try:
        order = await service.update_order(order_id, data)
    except OrderNotFoundError:
        raise HTTPException(status_code=404, detail="Order not found")
    _notify_via_db(
        db,
        WebSocketEvent(
            event="order_updated",
            data=order,
        ).model_dump(),
    )
    return order


@router.patch("/{order_id}/status", response_model=OrderResponse)
async def change_order_status(
    order_id: int,
    data: StatusUpdate,
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    """Update only the status of an order."""
    service = OrderService(db)
    try:
        order = await service.update_status(order_id, data)
    except OrderNotFoundError:
        raise HTTPException(status_code=404, detail="Order not found")
    _notify_via_db(
        db,
        WebSocketEvent(
            event="status_changed",
            data=order,
        ).model_dump(),
    )
    return order


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an order."""
    service = OrderService(db)
    try:
        order = await service.delete_order(order_id)
    except OrderNotFoundError:
        raise HTTPException(status_code=404, detail="Order not found")
    _notify_via_db(
        db,
        WebSocketEvent(
            event="order_deleted",
            data=order,
        ).model_dump(),
    )
