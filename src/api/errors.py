"""Единый формат ошибок API: {"error": "<код>", "detail": "<описание>>}."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.domain.exceptions import (
    AccessDenied,
    DomainError,
    DuplicateItemsError,
    InvalidPayload,
    InvalidTransition,
    ObjectNotFound,
)

# доменная ошибка -> HTTP-код
_STATUS_BY_DOMAIN_ERROR: dict[type[DomainError], int] = {
    ObjectNotFound: 404,
    AccessDenied: 403,
    InvalidTransition: 409,
    InvalidPayload: 422,
    DuplicateItemsError: 422,
}


def _error_response(status: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, "detail": detail})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        status = _STATUS_BY_DOMAIN_ERROR.get(type(exc), 500)
        return _error_response(status, exc.code, str(exc))

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return _error_response(422, "validation_error", exc.errors()[0]["msg"])

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        return _error_response(500, "internal_error", "Внутренняя ошибка сервера")
