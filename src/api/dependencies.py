from typing import Annotated
from urllib.parse import unquote

from fastapi import Header

from src.domain.exceptions import InvalidPayload
from src.domain.order import Action, Role


def parse_role(header: str | None) -> Role:
    if header is None:
        raise InvalidPayload("Не передан заголовок X-Role")
    try:
        return Role(header)
    except ValueError as e:
        raise InvalidPayload(f"Неизвестная роль в X-Role: {header}") from e

def parse_action(name: str) -> Action:
    try:
        return Action(name)
    except ValueError as e:
        raise InvalidPayload(f"Неизвестное действие: {name}") from e


def parse_actor(header: str | None) -> str:
    """Декодирует X-Actor из URL-safe формата (браузер кодирует не-ASCII)."""
    if header is None:
        raise InvalidPayload("Не передан заголовок X-Actor")
    return unquote(header)


XRole = Annotated[Role, Header(alias="X-Role")]
XActor = Annotated[str, Header(alias="X-Actor", min_length=1, max_length=128)]
