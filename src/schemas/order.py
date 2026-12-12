"""Pydantic-схемы запросов и ответов API заказов."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class OrderItemCreate(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(gt=0)


class OrderCreate(BaseModel):
    customer_phone: str = Field(min_length=5, max_length=20)
    delivery_address: str = Field(min_length=3)
    items: list[OrderItemCreate] = Field(min_length=1)
    actor: str = Field(default="buyer", min_length=1, max_length=128)


class VerifyPrescriptionPayload(BaseModel):
    verified: bool


class OrderActionRequest(BaseModel):
    comment: str | None = None
    verified: bool | None = None


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    drug_name: str
    quantity: int
    unit_price: Decimal
    rx_required: bool


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    status: str
    customer_phone: str
    delivery_address: str
    total_amount: Decimal
    requires_prescription: bool
    prescription_verified: bool | None
    prescription_path: str | None
    packed: bool
    courier_assigned: bool
    payment_due_at: datetime | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemRead]


class OrderListRead(BaseModel):
    total: int
    items: list[OrderRead]


class OrderHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class ActionRead(BaseModel):
    action: str


class HealthRead(BaseModel):
    status: str
    db: str
