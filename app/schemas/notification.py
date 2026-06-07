"""
Pydantic schemas for notifications / activity log.
"""

from datetime import datetime

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    """Schema returned when listing notifications."""
    id: int
    event_type: str
    order_id: int | None
    message: str
    details: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}
