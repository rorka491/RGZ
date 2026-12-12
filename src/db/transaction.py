from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession


class SQLAlchemyTransaction:
    """Асинхронный контекст транзакции.

    Успех -> commit; ошибка -> rollback.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self._committed = False

    async def __aenter__(self) -> "SQLAlchemyTransaction":
        if not self.session.in_transaction():
            await self.session.begin()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if exc_type is None:
            await self.session.commit()
            self._committed = True
        else:
            await self.session.rollback()

    @property
    def committed(self) -> bool:
        return self._committed
