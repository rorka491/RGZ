from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from src.domain.exceptions import InvalidTransition
from src.domain.order import CancelReason, OrderStatus

if TYPE_CHECKING:
    from src.db.models import Order


class OrderState:
    name: OrderStatus

    def _reject(self, action: str) -> InvalidTransition:
        return InvalidTransition(
            f"Действие «{action}» недоступно в статусе «{self.name}»"
        )

    def _cancel_with(self, order: Order, reason: CancelReason) -> None:
        order.cancel_reason = reason
        order.transition_to(OrderStatus.CANCELLED)

    def route(self, order: Order) -> None:
        raise self._reject("route")

    def expire(self, order: Order) -> None:
        raise self._reject("expire")

    def mark_paid(self, order: Order) -> None:
        raise self._reject("mark_paid")

    # --- проверка рецепта ---
    def verify_prescription(self, order: Order, verified: bool) -> None:
        raise self._reject("verify_prescription")

    # --- склад и курьер ---
    def mark_packed(self, order: Order) -> None:
        raise self._reject("mark_packed")

    def assign_courier(self, order: Order) -> None:
        raise self._reject("assign_courier")

    def mark_delivered(self, order: Order) -> None:
        raise self._reject("mark_delivered")

    # --- действия пользователя ---
    def cancel(self, order: Order) -> None:
        raise self._reject("cancel")

    def confirm_delivery(self, order: Order) -> None:
        raise self._reject("confirm_delivery")

    def refund(self, order: Order) -> None:
        raise self._reject("refund")


class CreatedState(OrderState):
    name = OrderStatus.CREATED

    def route(self, order):
        if order.requires_prescription:
            order.transition_to(OrderStatus.ON_REVIEW)
        else:
            order.transition_to(OrderStatus.AWAITING_PAYMENT)

    def cancel(self, order):
        self._cancel_with(order, CancelReason.BY_USER)


class OnReviewState(OrderState):
    name = OrderStatus.ON_REVIEW

    def verify_prescription(self, order, verified):
        if verified:
            order.prescription_verified = True
            order.transition_to(OrderStatus.AWAITING_PAYMENT)
        else:
            # рецепт не прошёл проверку — заказ уходит на отмену
            self._cancel_with(order, CancelReason.PRESCRIPTION_REJECTED)

    def cancel(self, order):
        # по таблице переходов отмена из on_review возвращает в created
        order.transition_to(OrderStatus.CREATED)


class AwaitingPaymentState(OrderState):
    name = OrderStatus.AWAITING_PAYMENT

    def mark_paid(self, order):
        order.transition_to(OrderStatus.PAID)

    def expire(self, order):
        self._cancel_with(order, CancelReason.PAYMENT_EXPIRED)

    def cancel(self, order):
        self._cancel_with(order, CancelReason.BY_USER)


class PaidState(OrderState):
    name = OrderStatus.PAID

    # Отмена оплаченного заказа в таблице не описана.
    # Пока она запрещена по умолчанию из базового класса.

    def mark_packed(self, order):
        order.packed = True
        self._try_start_delivery(order)

    def assign_courier(self, order):
        order.courier_assigned = True
        self._try_start_delivery(order)

    def _try_start_delivery(self, order):
        # Сборка и подбор курьера идут параллельно,
        # переход происходит, когда выполнены оба условия.
        if order.packed and order.courier_assigned:
            order.transition_to(OrderStatus.IN_DELIVERY)


class InDeliveryState(OrderState):
    name = OrderStatus.IN_DELIVERY

    def mark_delivered(self, order):
        order.transition_to(OrderStatus.DELIVERED)


class DeliveredState(OrderState):
    name = OrderStatus.DELIVERED

    def confirm_delivery(self, order):
        # Подтверждение доставки покупателем завершает заказ.
        order.delivered_at = datetime.now(UTC)
        order.transition_to(OrderStatus.COMPLETED)

    def refund(self, order):
        # Сам возврат денег — доменное событие, обрабатывается в application-слое.
        order.transition_to(OrderStatus.REFUNDED)


class CompletedState(OrderState):
    name = OrderStatus.COMPLETED  # терминальное: все действия запрещены


class CancelledState(OrderState):
    name = OrderStatus.CANCELLED  # терминальное: все действия запрещены


class RefundedState(OrderState):
    name = OrderStatus.REFUNDED   # терминальное: все действия запрещены


STATES: dict[OrderStatus, OrderState] = {
    state.name: state
    for state in (
        CreatedState(),
        OnReviewState(),
        AwaitingPaymentState(),
        PaidState(),
        InDeliveryState(),
        DeliveredState(),
        CompletedState(),
        CancelledState(),
        RefundedState(),
    )
}
