from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.routers import health
from app.core.database import get_engine
from app.core.exceptions import DatabaseUnavailableError


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Ayarlar eksikse uygulama ilk istekte değil, açılışta durur.
    engine = get_engine()
    yield
    engine.dispose()


app = FastAPI(title="Berber Randevu API", lifespan=lifespan)


@app.exception_handler(DatabaseUnavailableError)
def handle_database_unavailable(
    _request: Request, _exc: DatabaseUnavailableError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Veritabanına ulaşılamıyor"},
    )


app.include_router(health.router)
