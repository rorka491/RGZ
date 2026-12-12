import uuid
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, File, Header, Query, UploadFile
from fastapi.responses import FileResponse

from src.api.dependencies import XRole, parse_action
from src.application.services.order import OrderService
from src.db.repositories import OrderHistoryRepository, OrderRepository
from src.db.uow import UnitOfWork
from src.domain.exceptions import InvalidPayload, ObjectNotFound
from src.schemas.order import (
    ActionRead,
    OrderActionRequest,
    OrderCreate,
    OrderHistoryRead,
    OrderListRead,
    OrderRead,
)

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


@router.post("", response_model=OrderRead, status_code=201)
@inject
async def create_order(
    data: OrderCreate,
    service: FromDishka[OrderService],
):
    return await service.create(data)


@router.get("", response_model=OrderListRead)
@inject
async def list_orders(
    repo: FromDishka[OrderRepository],
    status: list[str] | None = Query(default=None, description="Фильтр по статусам"),
    created_from: datetime | None = Query(default=None),
    created_to: datetime | None = Query(default=None),
    min_total_amount: Decimal | None = Query(default=None, gt=0),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> OrderListRead:
    items, total = await repo.list(
        statuses=status,
        created_from=created_from,
        created_to=created_to,
        min_total_amount=min_total_amount,
        limit=limit,
        offset=offset,
    )
    return OrderListRead(total=total, items=items)


@router.get("/{order_id}", response_model=OrderRead)
@inject
async def get_order(
    order_id: uuid.UUID,
    repo: FromDishka[OrderRepository],
):
    return await repo.get_or_raise(order_id)


@router.get("/{order_id}/actions", response_model=list[ActionRead])
@inject
async def list_actions(
    order_id: uuid.UUID,
    service: FromDishka[OrderService],
    repo: FromDishka[OrderRepository],
    role: XRole,
) -> list[ActionRead]:
    order = await repo.get_or_raise(order_id)
    actions = service.available_actions(order.state, role)
    return [ActionRead(action=a.value) for a in actions]


@router.post("/{order_id}/actions/{action_name}", response_model=OrderRead)
@inject
async def perform_action(
    order_id: uuid.UUID,
    action_name: str,
    body: OrderActionRequest,
    service: FromDishka[OrderService],
    role: XRole,
    actor: str = Header(alias="X-Actor", min_length=1, max_length=128),
):
    action = parse_action(action_name)
    return None
    return await service.perform_action(
        order_id,
        action,
        role,
        actor,
        comment=body.comment,
        verified=body.verified,
    )


@router.get("/{order_id}/history", response_model=list[OrderHistoryRead])
@inject
async def get_цhistory(
    order_id: uuid.UUID,
    repo: FromDishka[OrderRepository],
    history_repo: FromDishka[OrderHistoryRepository],
):
    # проверка существования заказа (404, если нет)
    await repo.get_or_raise(order_id)
    records = await history_repo.list_by_order(order_id)
    return records


# --- рецепт заказа ---

PRESCRIPTIONS_DIR = Path("uploads/prescriptions")
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 МБ


@router.post("/{order_id}/prescription", response_model=OrderRead, status_code=201)
@inject
async def upload_prescription(
    order_id: uuid.UUID,
    uow: FromDishka[UnitOfWork],
    repo: FromDishka[OrderRepository],
    file: UploadFile = File(...),
):
    """Загрузить изображение рецепта к заказу (только пока заказ ждёт проверки)."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise InvalidPayload(
            f"Допустимые форматы изображения: {sorted(ALLOWED_IMAGE_TYPES)}"
        )

    content = await file.read()
    if len(content) > MAX_IMAGE_SIZE:
        raise InvalidPayload("Размер изображения не более 5 МБ")

    async with uow.transaction:
        order = await repo.get_or_raise(order_id)
        if order.status != "on_review":
            raise InvalidPayload("Рецепт можно загрузить только для заказа на проверке")

        PRESCRIPTIONS_DIR.mkdir(parents=True, exist_ok=True)
        ext = Path(file.filename or "prescription").suffix or ".png"
        path = PRESCRIPTIONS_DIR / f"{order_id}{ext}"
        path.write_bytes(content)

        order.prescription_path = str(path)
        await repo.save(order)

    return order


@router.get("/{order_id}/prescription")
@inject
async def get_prescription(
    order_id: uuid.UUID,
    repo: FromDishka[OrderRepository],
) -> FileResponse:
    """Получить изображение рецепта заказа."""
    order = await repo.get_or_raise(order_id)
    if not order.prescription_path:
        raise ObjectNotFound("Рецепт не загружен")

    path = Path(order.prescription_path)
    if not path.exists():
        raise ObjectNotFound("Файл рецепта отсутствует на диске")

    return FileResponse(path)
