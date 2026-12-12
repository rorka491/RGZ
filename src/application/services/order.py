from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import joinedload

from src.db.models import Order, OrderHistory, OrderItem
from src.db.uow import UnitOfWork
from src.domain.exceptions import AccessDenied, DuplicateItemsError, InvalidPayload
from src.domain.order import ACTION_ROLES, Action, OrderStatus, Role
from src.domain.states import OrderState
from src.schemas.order import OrderCreate

PAYMENT_TIMEOUT = timedelta(hours=2)


_STATE_METHOD: dict[Action, str] = {
    Action.ROUTE: "route",
    Action.CANCEL: "cancel",
    Action.VERIFY_PRESCRIPTION: "verify_prescription",
    Action.MARK_PAID: "mark_paid",
    Action.EXPIRE: "expire",
    Action.PACK: "mark_packed",
    Action.ASSIGN_COURIER: "assign_courier",
    Action.DELIVER: "mark_delivered",
    Action.CONFIRM_DELIVERY: "confirm_delivery",
    Action.REFUND: "refund",
}

_ORDER_WITH_ITEMS = (joinedload(Order.items),)


async def publish_order_event(
    event_name: str, order_id: object, payload: dict
) -> None:
    """Опубликовать событие в брокер (после успешного commit)."""
    from src.events.broker import broker

    await broker.publish(
        {"event": event_name, "order_id": str(order_id), "payload": payload}
    )


class OrderService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    # --- создание ---

    async def create(self, data: OrderCreate) -> Order:
        product_ids = [item.product_id for item in data.items]
        if len(set(product_ids)) != len(product_ids):
            raise DuplicateItemsError("Один и тот же товар встречается в заказе дважды")

        async with self.uow.transaction:
            products = await self.uow.product_repo.get_by_ids(product_ids)
            by_id = {p.id: p for p in products}

            missing = sorted(str(pid) for pid in set(product_ids) - by_id.keys())
            if missing:
                raise InvalidPayload(f"Товары не найдены: {missing}")

            items: list[OrderItem] = []
            total = 0
            requires_prescription = False

            for item in data.items:
                product = by_id[item.product_id]
                items.append(
                    OrderItem(
                        product_id=product.id,
                        drug_name=product.name,
                        quantity=item.quantity,
                        unit_price=product.price,
                        rx_required=product.rx_required,
                    )
                )
                total += product.price * item.quantity
                requires_prescription = requires_prescription or product.rx_required

            order = Order(
                number=await self.uow.order_repo.next_number(),
                customer_phone=data.customer_phone,
                delivery_address=data.delivery_address,
                total_amount=total,
                requires_prescription=requires_prescription,
                status=OrderStatus.CREATED.value,
                items=items,
            )
            await self.uow.order_repo.save(order)

            # создание: from_status = NULL
            await self._add_history(
                order, Action.CREATE, to_status=OrderStatus.CREATED,
                from_status=None, role=Role.BUYER, actor=data.actor,
            )

            if requires_prescription:
                # рецепт должен проверить фармацевт, оплату пока не ждём
                order.transition_to(OrderStatus.ON_REVIEW)
                await self._add_history(
                    order, Action.ROUTE, to_status=OrderStatus.ON_REVIEW,
                    from_status=OrderStatus.CREATED, role=Role.SYSTEM, actor="system",
                )
                self.uow.after_commit(
                    publish_order_event,
                    "order_created",
                    order.id,
                    {
                        "status": order.status,
                        "number": order.number,
                        "message": "Новый заказ на проверку рецепта",
                    },
                )
            else:
                await self._mark_awaiting_payment(order)

        await self.uow.run_after_commit()
        return order



    async def perform_action(
        self,
        order_id: UUID,
        action: Action,
        role: Role,
        actor: str,
        comment: str | None = None,
        verified: bool | None = None,
    ) -> Order:
        """Выполнить действие над заказом.

        Проверяется:
        - право роли на действие (403);
        - допустимость действия в текущем состоянии (409 — из стейта);
        - условия перехода (422).
        """
        allowed_roles = ACTION_ROLES.get(action)
        if allowed_roles is None or role not in allowed_roles:
            raise AccessDenied(f"Роль «{role}» не может выполнить действие «{action}»")

        async with self.uow.transaction:
            order = await self.uow.order_repo.get_or_raise(
                order_id, options=_ORDER_WITH_ITEMS
            )
            from_status = OrderStatus(order.status)
            state = order.state

            if action == Action.VERIFY_PRESCRIPTION:
                if verified is None:
                    raise InvalidPayload("Для verify_prescription требуется поле verified")
                state.verify_prescription(order, verified)
            else:
                getattr(state, _STATE_METHOD[action])(order)

            await self._add_history(
                order, action, to_status=OrderStatus(order.status),
                from_status=from_status, role=role, actor=actor, comment=comment,
            )
            
            # Отправляем событие только если статус действительно изменился
            if OrderStatus(order.status) != from_status:
                self.uow.after_commit(
                    publish_order_event,
                    "order_status_changed",
                    order.id,
                    {
                        "status": order.status,
                        "number": order.number,
                        "from_status": from_status.value,
                        "action": action.value,
                        "actor_role": role.value,
                    },
                )

        await self.uow.run_after_commit()
        return order

    # --- доступные действия ---

    def available_actions(self, state, role: Role) -> list[Action]:
        """Действия, доступные роли в текущем состоянии, без учёта условий."""
        result: list[Action] = []
        for action, method_name in _STATE_METHOD.items():
            if not self._allowed_for_role(action, role):
                continue
            if self._is_overridden(state, method_name):
                result.append(action)
        return result

    @staticmethod
    def _is_overridden(state, method_name: str) -> bool:
        """Действие разрешено, если состояние переопределило метод базового класса."""
        current = getattr(type(state), method_name, None)
        base = getattr(OrderState, method_name, None)
        return current is not base

    def _allowed_for_role(self, action: Action, role: Role) -> bool:
        allowed = ACTION_ROLES.get(action)
        return allowed is not None and role in allowed

    # --- служебные ---

    async def _mark_awaiting_payment(self, order: Order) -> None:
        order.transition_to(OrderStatus.AWAITING_PAYMENT)
        order.payment_due_at = datetime.now(UTC) + PAYMENT_TIMEOUT
        await self._add_history(
            order, Action.ROUTE, to_status=OrderStatus.AWAITING_PAYMENT,
            from_status=OrderStatus.CREATED, role=Role.SYSTEM, actor="system",
        )
        self.uow.after_commit(
            publish_order_event,
            "order_status_changed",
            order.id,
            {
                "status": order.status,
                "number": order.number,
                "from_status": OrderStatus.CREATED.value,
                "action": Action.ROUTE.value,
                "actor_role": Role.SYSTEM.value,
            },
        )

    async def _add_history(
        self,
        order: Order,
        action: Action,
        to_status: OrderStatus,
        from_status: OrderStatus | None,
        role: Role,
        actor: str,
        comment: str | None = None,
    ) -> None:
        record = OrderHistory(
            order_id=order.id,
            action=action.value,
            from_status=from_status.value if from_status else None,
            to_status=to_status.value,
            actor_role=role.value,
            actor=actor,
            comment=comment,
            occurred_at=datetime.now(UTC),
        )
        await self.uow.order_history_repo.save(record)
