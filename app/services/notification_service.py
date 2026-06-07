"""
Notification service — logs order change events into the notifications table.
"""

import json
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.schemas.notification import NotificationResponse

logger = logging.getLogger(__name__)


class NotificationService:
    """Service for recording and retrieving notifications."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def log(
        self,
        event_type: str,
        order_id: int | None,
        message: str,
        details: dict | None = None,
    ) -> NotificationResponse:
        """Create a new notification entry."""
        note = Notification(
            event_type=event_type,
            order_id=order_id,
            message=message,
            details=details,
        )
        self.db.add(note)
        await self.db.flush()
        await self.db.refresh(note)
        logger.info("Notification logged: %s — %s", event_type, message)
        return NotificationResponse.model_validate(note)

    async def get_all(self, limit: int = 50) -> list[NotificationResponse]:
        """Return recent notifications, newest first."""
        result = await self.db.execute(
            select(Notification).order_by(Notification.id.desc()).limit(limit)
        )
        return [NotificationResponse.model_validate(n) for n in result.scalars().all()]

    @staticmethod
    def _format_order_created(data: dict) -> str:
        return (
            f"Order #{data['id']} created — "
            f"Customer: {data.get('customer_name', '?')}, "
            f"Product: {data.get('product_name', '?')}, "
            f"Status: {data.get('status', '?')}"
        )

    @staticmethod
    def _format_order_updated(before: dict, after: dict) -> tuple[str, dict]:
        """Build a human message and a details dict showing what changed."""
        changes = {}
        for field in ("customer_name", "product_name", "status"):
            old = before.get(field)
            new = after.get(field)
            if old != new:
                changes[field] = {"from": old, "to": new}

        parts = [f"Order #{after['id']} updated"]
        for field, vals in changes.items():
            parts.append(f"{field}: {vals['from']} → {vals['to']}")
        return " — ".join(parts), changes

    @staticmethod
    def _format_status_changed(before: dict, after: dict) -> tuple[str, dict]:
        old_status = before.get("status", "?")
        new_status = after.get("status", "?")
        msg = f"Order #{after['id']} status changed: {old_status} → {new_status}"
        details = {"from": old_status, "to": new_status}
        return msg, details

    @staticmethod
    def _format_order_deleted(data: dict) -> str:
        return (
            f"Order #{data['id']} deleted — "
            f"was Customer: {data.get('customer_name', '?')}, "
            f"Product: {data.get('product_name', '?')}"
        )
