from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI

from src.api.errors import register_error_handlers
from src.api.health import router as health_router
from src.api.orders import router as orders_router
from src.api.products import router as products_router
from src.api.ws import router as ws_router
from src.dependencies.container import container
from src.web.pages import router as web_router

app = FastAPI(title="RGZ: Интернет-аптека")

register_error_handlers(app)
app.include_router(health_router)
app.include_router(orders_router)
app.include_router(products_router)
app.include_router(ws_router)
app.include_router(web_router)

setup_dishka(container, app)
