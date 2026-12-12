from enum import StrEnum


class OrderStatus(StrEnum):
    CREATED = "created"
    ON_REVIEW = "on_review"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    IN_DELIVERY = "in_delivery"
    DELIVERED = "delivered"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


TERMINAL_STATUSES = frozenset(
    {OrderStatus.COMPLETED, OrderStatus.CANCELLED, OrderStatus.REFUNDED}
)


class CancelReason(StrEnum):
    BY_USER = "by_user"
    PAYMENT_EXPIRED = "payment_expired"
    PRESCRIPTION_REJECTED = "prescription_rejected"


class Role(StrEnum):
    """Роли процесса (BPMN). Передаются в заголовке X-Role."""

    BUYER = "buyer"
    PHARMACIST = "pharmacist"
    WAREHOUSE = "warehouse"
    COURIER = "courier"
    SYSTEM = "system"


class Action(StrEnum):
    """Коды действий над заказом (таблица переходов)."""

    CREATE = "create"
    ROUTE = "route"
    VERIFY_PRESCRIPTION = "verify_prescription"
    CANCEL = "cancel"
    MARK_PAID = "mark_paid"
    EXPIRE = "expire"
    PACK = "pack"
    ASSIGN_COURIER = "assign_courier"
    START_DELIVERY = "start_delivery"
    DELIVER = "deliver"
    CONFIRM_DELIVERY = "confirm_delivery"
    REFUND = "refund"


# Кто выполняет каждое действие: действие -> допустимые роли.
ACTION_ROLES: dict[Action, frozenset[Role]] = {
    Action.CREATE: frozenset({Role.BUYER}),
    Action.ROUTE: frozenset({Role.SYSTEM}),
    Action.VERIFY_PRESCRIPTION: frozenset({Role.PHARMACIST}),
    Action.CANCEL: frozenset({Role.BUYER}),
    Action.MARK_PAID: frozenset({Role.SYSTEM, Role.BUYER}),
    Action.EXPIRE: frozenset({Role.SYSTEM}),
    Action.PACK: frozenset({Role.WAREHOUSE}),
    Action.ASSIGN_COURIER: frozenset({Role.SYSTEM, Role.WAREHOUSE}),
    Action.DELIVER: frozenset({Role.COURIER}),
    Action.CONFIRM_DELIVERY: frozenset({Role.BUYER}),
    Action.REFUND: frozenset({Role.BUYER}),
}