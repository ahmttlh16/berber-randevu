from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routers import appointments, auth, barbers, health, services, users
from app.core.database import get_engine
from app.core.exceptions import (
    AppError,
    AuthenticationError,
    ConflictError,
    DatabaseUnavailableError,
    InvalidRequestError,
    NotFoundError,
    PermissionDeniedError,
)

ERROR_STATUS_CODES: dict[type[AppError], int] = {
    AuthenticationError: status.HTTP_401_UNAUTHORIZED,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    InvalidRequestError: 422,
    DatabaseUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
}


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Ayarlar eksikse uygulama ilk istekte değil, açılışta durur.
    engine = get_engine()
    yield
    engine.dispose()


app = FastAPI(title="Berber Randevu API", lifespan=lifespan)


@app.exception_handler(AppError)
def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    headers = (
        {"WWW-Authenticate": "Bearer"}
        if isinstance(exc, AuthenticationError)
        else None
    )
    return JSONResponse(
        status_code=ERROR_STATUS_CODES.get(
            type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR
        ),
        content={"detail": exc.message},
        headers=headers,
    )


@app.exception_handler(RequestValidationError)
def handle_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Varsayılan yanıt gönderilen değerleri (ör. şifreyi) geri döndürür, burada çıkarılır.
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
                for error in exc.errors()
            ]
        },
    )


api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(barbers.public_router)
api_router.include_router(barbers.admin_router)
api_router.include_router(services.public_router)
api_router.include_router(services.admin_router)
api_router.include_router(appointments.router)

app.include_router(health.router)
app.include_router(api_router)
