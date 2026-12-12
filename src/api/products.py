from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter
from src.db.repositories import ProductRepository
from src.schemas.product import ProductRead


router = APIRouter(prefix="/api/v1/products", tags=["products"])

@router.get("", response_model=list[ProductRead])
@inject
async def list_products(repo: FromDishka[ProductRepository]):
    return await repo.all()