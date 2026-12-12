"""Доменные ошибки. Код HTTP назначается в слое API."""


class DomainError(Exception):
    """Базовая ошибка домена."""

    code = "domain_error"


class ObjectNotFound(DomainError):
    """Сущность не найдена (404)."""

    code = "not_found"


class AccessDenied(DomainError):
    """Роль не имеет права на действие (403)."""

    code = "forbidden"


class InvalidTransition(DomainError):
    """Действие недопустимо в текущем состоянии (409)."""

    code = "invalid_transition"


class InvalidPayload(DomainError):
    """Не выполнено условие перехода или неверные данные (422)."""

    code = "invalid_payload"


class DuplicateItemsError(DomainError):
    """Один и тот же товар встречается в заказе дважды (422)."""

    code = "duplicate_items"
