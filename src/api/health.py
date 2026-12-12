"""Проверка работоспособности: SELECT 1 в БД."""

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.order import HealthRead

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthRead)
@inject
async def health(session: FromDishka[AsyncSession]) -> HealthRead | JSONResponse:
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "db": "unavailable"},
        )
    return HealthRead(status="ok", db="ok")
