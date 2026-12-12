import uuid
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from sqlalchemy.sql.base import ExecutableOption

from src.db.base import BaseModelPK
from src.db.models import Order, OrderHistory, OrderItem, Product, order_number_seq
from src.domain.exceptions import ObjectNotFound

M = TypeVar("M", bound=BaseModelPK)


class BaseSQLAlchemyRepository(Generic[M]):
    model: type[M]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _get_query(self, *, options: Sequence[ExecutableOption] = ()) -> Select[M]:
        return select(self.model).options(*options)

    async def get_by_id(
        self,
        id: uuid.UUID,
        *,
        options: Sequence[ExecutableOption] = (),
    ) -> M | None:
        stmt = self._get_query(options=options).where(self.model.id == id)
        result = await self.session.execute(stmt)
        return result.unique().scalar_one_or_none()

    async def get_or_raise(
        self, id: uuid.UUID, *, options: Sequence[ExecutableOption] = ()
    ) -> M:
        obj = await self.get_by_id(id, options=options)
        if obj is None:
            raise ObjectNotFound(f"{self.model.__name__} {id} not found")
        return obj

    async def save(self, obj: M) -> M:
        self.session.add(obj)
        await self.session.flush()
        # refresh заполняет server_default (created_at и т.п.),
        # чтобы сериализация не делала lazy IO
        await self.session.refresh(obj)
        return obj


class OrderRepository(BaseSQLAlchemyRepository[Order]):
    model = Order

    # Поля, которые меняются напрямую (не через действия)
    UPDATABLE_FIELDS = frozenset({"customer_phone", "delivery_address", "payment_due_at"})

    async def update(self, obj: Order, **kwargs) -> Order:
        forbidden = set(kwargs) - self.UPDATABLE_FIELDS
        if forbidden:
            raise AttributeError(f"Поля {sorted(forbidden)} меняются только через действия")
        for field, value in kwargs.items():
            setattr(obj, field, value)
        return await self.save(obj)

    async def list(
        self,
        *,
        statuses: Sequence[str] | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        min_total_amount: Decimal | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Order], int]:
        """Список с фильтрами и общее число записей."""
        stmt = select(Order)
        if statuses:
            stmt = stmt.where(Order.status.in_(statuses))
        if created_from is not None:
            stmt = stmt.where(Order.created_at >= created_from)
        if created_to is not None:
            stmt = stmt.where(Order.created_at <= created_to)
        if min_total_amount is not None:
            stmt = stmt.where(Order.total_amount >= min_total_amount)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = (
            stmt.options(joinedload(Order.items))
            .order_by(Order.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.unique().scalars().all()), total

    async def next_number(self) -> str:
        """Человекочитаемый уникальный номер из последовательности БД."""
        seq = await self.session.scalar(select(order_number_seq.next_value()))
        return f"ORD-{datetime.now():%Y%m%d}-{int(seq):06d}"


class OrderItemRepository(BaseSQLAlchemyRepository[OrderItem]):
    model = OrderItem


class ProductRepository(BaseSQLAlchemyRepository[Product]):
    model = Product

    async def get_by_ids(self, ids: Sequence[uuid.UUID]) -> list[Product]:
        if not ids:
            return []
        stmt = select(Product).where(Product.id.in_(ids))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def all(self) -> list[Product]:
        stmt = select(Product).order_by(Product.name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class OrderHistoryRepository(BaseSQLAlchemyRepository[OrderHistory]):
    model = OrderHistory

    async def list_by_order(self, order_id: uuid.UUID) -> list[OrderHistory]:
        stmt = (
            select(OrderHistory)
            .where(OrderHistory.order_id == order_id)
            .order_by(OrderHistory.occurred_at, OrderHistory.id)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
