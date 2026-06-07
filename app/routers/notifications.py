"""
Notifications REST API router.

Provides read-only access to the notification / activity log.
"""

from fastapi import APIRouter, Depends

from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.notification import NotificationResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationResponse])
async def list_notifications(
    db: AsyncSession = Depends(get_db),
    limit: int = 50,
) -> list[NotificationResponse]:
    """Return recent notifications, newest first."""
    service = NotificationService(db)
    return await service.get_all(limit=limit)
