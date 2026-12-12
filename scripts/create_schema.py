import asyncio

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.config import settings
from src.db.base import Base
from src.db.models import Product


async def create_schema() -> None:
    engine = create_async_engine(settings.POSTGRES_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # последовательность для номеров заказов
        await conn.execute(
            text("CREATE SEQUENCE IF NOT EXISTS order_number_seq")
        )
    await engine.dispose()
    print("Схема БД создана")


async def seed_products() -> None:
    """Наполнение справочника товаров для демонстрации и smoke-теста."""
    engine = create_async_engine(settings.POSTGRES_URL)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        existing = await session.scalar(select(Product).limit(1))
        if existing is None:
            from decimal import Decimal

            session.add_all(
                [
                    Product(
                        name="Аспирин",
                        price=Decimal("150.00"),
                        rx_required=False,
                    ),
                    Product(
                        name="Нурофен",
                        price=Decimal("320.50"),
                        rx_required=False,
                    ),
                    Product(
                        name="Амоксициллин",
                        price=Decimal("210.00"),
                        rx_required=True,
                    ),
                ]
            )
            await session.commit()
            print("Справочник товаров заполнен")
        else:
            print("Справочник товаров уже заполнен")
    await engine.dispose()


def main() -> None:
    asyncio.run(create_schema())
    asyncio.run(seed_products())


if __name__ == "__main__":
    main()
