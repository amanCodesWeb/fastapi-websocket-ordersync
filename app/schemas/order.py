"""
Pydantic schemas for order request/response serialisation.

All request bodies are validated with Pydantic v2. Response schemas
include the server-computed fields (id, updated_at).
"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class OrderCreate(BaseModel):
    """Schema for creating a new order."""
    customer_name: str = Field(..., min_length=1, max_length=255, description="Customer full name")
    product_name: str = Field(..., min_length=1, max_length=255, description="Product name")
    status: str = Field(default="pending", description="Order status")

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"pending", "shipped", "delivered"}
        if v.lower() not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(sorted(allowed))}")
        return v.lower()


class OrderUpdate(BaseModel):
    """Schema for updating an existing order. All fields optional."""
    customer_name: str | None = Field(None, min_length=1, max_length=255)
    product_name: str | None = Field(None, min_length=1, max_length=255)
    status: str | None = Field(None)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str | None) -> str | None:
        if v is None:
            return v
        allowed = {"pending", "shipped", "delivered"}
        if v.lower() not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(sorted(allowed))}")
        return v.lower()


class StatusUpdate(BaseModel):
    """Schema for updating only the order status."""
    status: str = Field(..., description="New status")

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"pending", "shipped", "delivered"}
        if v.lower() not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(sorted(allowed))}")
        return v.lower()


class OrderResponse(BaseModel):
    """Schema returned when reading an order."""
    id: int
    customer_name: str
    product_name: str
    status: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class WebSocketEvent(BaseModel):
    """Payload broadcast over WebSocket when an order changes."""
    event: str  # order_created | order_updated | order_deleted | status_changed
    data: OrderResponse
