
from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.repositories import (
    OrderHistoryRepository,
    OrderItemRepository,
    OrderRepository,
    ProductRepository,
)
from src.db.transaction import SQLAlchemyTransaction
from src.db.uow import UnitOfWork


class RepositoryProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_transaction(self, session: AsyncSession) -> SQLAlchemyTransaction:
        return SQLAlchemyTransaction(session)

    @provide(scope=Scope.REQUEST)
    def get_order_repo(self, session: AsyncSession) -> OrderRepository:
        return OrderRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_order_item_repo(self, session: AsyncSession) -> OrderItemRepository:
        return OrderItemRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_order_history_repo(self, session: AsyncSession) -> OrderHistoryRepository:
        return OrderHistoryRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_product_repo(self, session: AsyncSession) -> ProductRepository:
        return ProductRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_uow(
        self,
        transaction: SQLAlchemyTransaction,
        order_repo: OrderRepository,
        order_item_repo: OrderItemRepository,
        order_history_repo: OrderHistoryRepository,
        product_repo: ProductRepository,
    ) -> UnitOfWork:
        return UnitOfWork(
            transaction=transaction,
            order_repo=order_repo,
            order_item_repo=order_item_repo,
            order_history_repo=order_history_repo,
            product_repo=product_repo,
        )
