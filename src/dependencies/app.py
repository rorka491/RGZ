from dishka import Provider, Scope, provide

from src.application.services.order import OrderService
from src.db.uow import UnitOfWork


class AppProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_order_service(self, uow: UnitOfWork) -> OrderService:
        return OrderService(uow)
