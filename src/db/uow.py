from typing import Any

from src.db.repositories import (
    OrderHistoryRepository,
    OrderItemRepository,
    OrderRepository,
    ProductRepository,
)
from src.db.transaction import SQLAlchemyTransaction


class UnitOfWork:
    def __init__(
        self,
        transaction: SQLAlchemyTransaction,
        order_repo: OrderRepository,
        order_item_repo: OrderItemRepository,
        order_history_repo: OrderHistoryRepository,
        product_repo: ProductRepository,
    ) -> None:
        self.transaction = transaction
        self.order_repo = order_repo
        self.order_item_repo = order_item_repo
        self.order_history_repo = order_history_repo
        self.product_repo = product_repo

        self._after_commit_hooks: list[tuple[Any, ...]] = []

    def after_commit(self, func: Any, *args: Any) -> None:
        self._after_commit_hooks.append((func, args))

    async def run_after_commit(self) -> None:
        for func, args in self._after_commit_hooks:
            result = func(*args)
            if hasattr(result, "__await__"):
                await result
        self._after_commit_hooks.clear()
