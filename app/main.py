from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.api.errors import error_responses, register_error_handlers
from app.api.routers import (
    appointments,
    auth,
    barbers,
    frontend,
    health,
    services,
    users,
)
from app.core.database import get_engine


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Ayarlar eksikse uygulama ilk istekte değil, açılışta durur.
    engine = get_engine()
    yield
    engine.dispose()


app = FastAPI(title="Berber Randevu API", lifespan=lifespan)
register_error_handlers(app)

api_router = APIRouter(prefix="/api/v1", responses=error_responses(503))
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(barbers.public_router)
api_router.include_router(barbers.admin_router)
api_router.include_router(services.public_router)
api_router.include_router(services.admin_router)
api_router.include_router(appointments.router)

app.include_router(health.router)
app.include_router(api_router)
app.include_router(frontend.router)
app.mount("/static", frontend.FrontendFiles(directory=frontend.STATIC_DIR))
