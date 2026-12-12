"""Фикстуры тестов: приложение и тестовая БД."""

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from main import app
from src.config import settings
from src.db.base import Base
from src.db.models import Product


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def engine():
    eng = create_async_engine(settings.POSTGRES_URL)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest.fixture(scope="session")
def client(engine) -> TestClient:
    """TestClient с контейнером, привязанным к тестовой БД."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
async def product_ids(engine) -> dict[str, str]:
    """Идентификаторы тестовых товаров: безрецептурный и рецептурный.

    Сидируется сам, тесты не зависят от содержимого БД.
    """
    from decimal import Decimal

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        session.add_all(
            [
                Product(name="Тест-БезРецепта", price=Decimal("100.00"), rx_required=False),
                Product(name="Тест-Рецепт", price=Decimal("200.00"), rx_required=True),
            ]
        )
        await session.commit()
        rows = (await session.execute(select(Product))).scalars().all()
        by_rx = {p.rx_required: str(p.id) for p in rows}
    return {
        "simple": by_rx[False],
        "rx": by_rx[True],
    }
