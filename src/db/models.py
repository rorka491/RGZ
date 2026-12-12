import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Sequence,
    String,
    Text,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import BaseModelPK
from src.domain.order import CancelReason, OrderStatus

STATUS_VALUES = [s.value for s in OrderStatus]
CANCEL_REASON_VALUES = [r.value for r in CancelReason]


class Order(BaseModelPK):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN (" + ", ".join(f"'{v}'" for v in STATUS_VALUES) + ")",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "cancel_reason IS NULL OR cancel_reason IN ("
            + ", ".join(f"'{v}'" for v in CANCEL_REASON_VALUES)
            + ")",
            name="ck_orders_cancel_reason",
        ),
        Index("ix_orders_status", "status"),
        Index(
            "ix_orders_payment_due",
            "payment_due_at",
            postgresql_where=text("status = 'awaiting_payment'"),
        ),
    )

    number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=OrderStatus.CREATED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Поля предметной области
    customer_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    delivery_address: Mapped[str] = mapped_column(Text, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    requires_prescription: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false()
    )
    prescription_verified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    prescription_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)

    packed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    courier_assigned: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false()
    )

    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=False,
        lazy="selectin",
    )
    history: Mapped[list["OrderHistory"]] = relationship(
        back_populates="order",
        order_by="OrderHistory.occurred_at",
        viewonly=True,
    )

    def transition_to(self, status: OrderStatus) -> None:
        """Смена статуса сущностью. История пишется сервисом."""
        self.status = status.value

    @property
    def state(self):
        """Объект состояния восстанавливается по значению status."""
        from src.domain.states import STATES

        return STATES[OrderStatus(self.status)]


class OrderItem(BaseModelPK):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        Index("ix_order_items_order_id", "order_id"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    drug_name: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    rx_required: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())

    order: Mapped["Order"] = relationship(back_populates="items")


class Product(BaseModelPK):
    """Справочник товаров аптеки."""

    __tablename__ = "products"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    rx_required: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())


class OrderHistory(BaseModelPK):
    """История действий: только добавляется, не изменяется и не удаляется."""

    __tablename__ = "order_history"
    __table_args__ = (
        Index("ix_order_history_order_id", "order_id"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)  # NULL при создании
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    order: Mapped["Order"] = relationship(back_populates="history")



order_number_seq = Sequence("order_number_seq")
