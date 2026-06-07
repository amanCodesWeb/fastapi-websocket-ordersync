"""
Notification ORM model.

Records every order change event — created, updated, status changed, deleted.
This provides an audit trail visible to the admin on the notifications page.
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="order_created | order_updated | status_changed | order_deleted"
    )
    order_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), nullable=False, default=func.now()
    )

    def __repr__(self) -> str:
        return f"<Notification #{self.id} type={self.event_type!r} order={self.order_id}>"
