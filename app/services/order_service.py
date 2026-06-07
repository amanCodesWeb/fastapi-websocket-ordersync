"""
Order service layer.

Encapsulates all database operations for orders. Logs every mutation
to the notifications table so the admin page has a change history.
"""

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order, OrderStatus
from app.schemas.order import (
    OrderCreate,
    OrderResponse,
    StatusUpdate,
)
from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class OrderServiceError(Exception):
    """Base exception for order service errors."""
    pass


class OrderNotFoundError(OrderServiceError):
    """Raised when an order ID does not exist."""
    pass


class OrderService:
    """
    Business logic for order CRUD operations.

    All public methods are async and accept an SQLAlchemy AsyncSession.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._notifier = NotificationService(db)

    async def create_order(self, data: OrderCreate) -> OrderResponse:
        """Create a new order and return the response schema."""
        order = Order(
            customer_name=data.customer_name.strip(),
            product_name=data.product_name.strip(),
            status=OrderStatus(data.status),
        )
        self.db.add(order)
        await self.db.flush()
        await self.db.refresh(order)
        logger.info("Created order id=%d", order.id)

        # Log notification
        order_data = OrderResponse.model_validate(order).model_dump()
        await self._notifier.log(
            event_type="order_created",
            order_id=order.id,
            message=NotificationService._format_order_created(order_data),
        )

        return OrderResponse.model_validate(order)

    async def get_all_orders(self) -> list[OrderResponse]:
        """Return every order in the database, ordered by newest first."""
        result = await self.db.execute(
            select(Order).order_by(Order.id.desc())
        )
        orders = result.scalars().all()
        return [OrderResponse.model_validate(o) for o in orders]

    async def get_order(self, order_id: int) -> OrderResponse:
        """Return a single order by ID."""
        order = await self._get_or_404(order_id)
        return OrderResponse.model_validate(order)

    async def update_order(self, order_id: int, data: OrderCreate) -> OrderResponse:
        """Fully replace an order's fields."""
        order = await self._get_or_404(order_id)
        before = OrderResponse.model_validate(order).model_dump()

        order.customer_name = data.customer_name.strip()
        order.product_name = data.product_name.strip()
        order.status = OrderStatus(data.status)
        order.updated_at = datetime.utcnow()
        await self.db.flush()
        await self.db.refresh(order)
        logger.info("Updated order id=%d", order.id)

        after = OrderResponse.model_validate(order).model_dump()
        msg, changes = NotificationService._format_order_updated(before, after)
        await self._notifier.log(
            event_type="order_updated",
            order_id=order.id,
            message=msg,
            details=changes,
        )

        return OrderResponse.model_validate(order)

    async def update_status(self, order_id: int, data: StatusUpdate) -> OrderResponse:
        """Update only the status of an order."""
        order = await self._get_or_404(order_id)
        before = OrderResponse.model_validate(order).model_dump()

        new_status = OrderStatus(data.status)
        order.status = new_status
        order.updated_at = datetime.utcnow()
        await self.db.flush()
        await self.db.refresh(order)
        logger.info("Status changed for order id=%d → %s", order.id, new_status.value)

        after = OrderResponse.model_validate(order).model_dump()
        msg, changes = NotificationService._format_status_changed(before, after)
        await self._notifier.log(
            event_type="status_changed",
            order_id=order.id,
            message=msg,
            details=changes,
        )

        return OrderResponse.model_validate(order)

    async def delete_order(self, order_id: int) -> OrderResponse | None:
        """Delete an order by ID. Returns the deleted order data."""
        order = await self._get_or_404(order_id)
        before = OrderResponse.model_validate(order).model_dump(mode="json")

        await self.db.delete(order)
        await self.db.flush()
        logger.info("Deleted order id=%d", order_id)

        await self._notifier.log(
            event_type="order_deleted",
            order_id=order_id,
            message=NotificationService._format_order_deleted(before),
            details=before,
        )

        return OrderResponse(**before)

    async def _get_or_404(self, order_id: int) -> Order:
        """Fetch an order or raise OrderNotFoundError."""
        result = await self.db.execute(
            select(Order).where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()
        if order is None:
            raise OrderNotFoundError(f"Order with id={order_id} not found")
        return order
