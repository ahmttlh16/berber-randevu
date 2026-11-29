"""Hataları ortak yanıt biçimine ve HTTP durum kodlarına çevirir."""

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException

from app.core.exceptions import (
    AppError,
    AuthenticationError,
    ConflictError,
    DatabaseUnavailableError,
    InvalidRequestError,
    NotFoundError,
    PermissionDeniedError,
)
from app.schemas.error import ErrorResponse, FieldError

logger = logging.getLogger(__name__)

APP_ERROR_STATUS_CODES: dict[type[AppError], int] = {
    AuthenticationError: 401,
    PermissionDeniedError: 403,
    NotFoundError: 404,
    ConflictError: 409,
    InvalidRequestError: 422,
    DatabaseUnavailableError: 503,
}

# /docs sayfasında gösterilen açıklamalar
STATUS_DESCRIPTIONS = {
    401: "Giriş yapılmamış, oturum geçersiz veya giriş bilgileri hatalı",
    403: "Bu işlem için yetki yok",
    404: "Kayıt bulunamadı",
    409: "İşlem mevcut durumla çakışıyor",
    422: "Gönderilen bilgiler geçersiz",
    503: "Veritabanına ulaşılamıyor",
}

# FastAPI ve Starlette'in kendi ürettiği hatalar (ör. bilinmeyen adres)
HTTP_ERROR_MESSAGES = {
    400: "İstek okunamadı",
    404: "Adres bulunamadı",
    405: "Bu adres bu HTTP metodunu desteklemiyor",
}

VALIDATION_MESSAGES = {
    "missing": "Bu alan zorunlu",
    "extra_forbidden": "Bu alan gönderilemez",
    "json_invalid": "Geçerli bir JSON değil",
    "string_type": "Metin olmalı",
    "string_too_short": "En az {min_length} karakter olmalı",
    "string_too_long": "En fazla {max_length} karakter olmalı",
    "string_pattern_mismatch": "Biçimi geçersiz",
    # Hem listelerde hem de SecretStr alanlarında (şifre) kullanılır.
    "too_short": "Uzunluğu en az {min_length} olmalı",
    "too_long": "Uzunluğu en fazla {max_length} olmalı",
    "greater_than_equal": "En az {ge} olmalı",
    "less_than_equal": "En fazla {le} olmalı",
    "decimal_max_digits": "En fazla {max_digits} basamak içerebilir",
    "decimal_max_places": "En fazla {decimal_places} ondalık basamak içerebilir",
    "decimal_whole_digits": "Tam kısmı en fazla {whole_digits} basamak olabilir",
    "timezone_aware": "UTC farkı içermeli (ör. +03:00)",
    "enum": "İzin verilen değerlerden biri olmalı",
    "literal_error": "İzin verilen değerlerden biri olmalı",
    "list_type": "Liste olmalı",
}

# Aynı türün farklı biçim hataları (ör. int_type ve int_parsing) ortak mesaj kullanır.
VALIDATION_PREFIX_MESSAGES = (
    ("int_", "Tam sayı olmalı"),
    ("bool_", "true veya false olmalı"),
    ("decimal_", "Geçerli bir sayı olmalı"),
    ("datetime_", "Geçerli bir tarih ve saat olmalı"),
    ("date_", "Geçerli bir tarih olmalı (ör. 2030-01-14)"),
    ("time_", "Geçerli bir saat olmalı (ör. 09:00)"),
)

# Şemalardaki ValueError mesajlarının başına Pydantic'in eklediği metin
CUSTOM_ERROR_PREFIX = "Value error, "


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    """Hata yanıtlarını /docs için tanımlar. `Any`, FastAPI'nin beklediği türdür."""
    return {
        code: {"model": ErrorResponse, "description": STATUS_DESCRIPTIONS[code]}
        for code in status_codes
    }


def _error_response(
    status_code: int,
    detail: str,
    *,
    errors: list[FieldError] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    content = ErrorResponse(detail=detail, errors=errors)
    return JSONResponse(
        status_code=status_code,
        content=content.model_dump(exclude_none=True),
        headers=headers,
    )


# Pydantic'in hata sözlüklerindeki değerlerin türü hataya göre değişir (Any).
def _to_field_error(error: Mapping[str, Any]) -> FieldError:
    """Gönderilen değeri (ör. şifreyi) yanıta eklemeden hatayı çevirir."""
    error_type: str = error["type"]
    location = [str(part) for part in error["loc"]]
    # İlk parça alanın yeridir: body, query veya path.
    if len(location) == 1 or error_type == "json_invalid":
        field = location[0]
    else:
        field = ".".join(location[1:])
    return FieldError(field=field, message=_validation_message(error_type, error))


def _validation_message(error_type: str, error: Mapping[str, Any]) -> str:
    message: str = error["msg"]
    if message.startswith(CUSTOM_ERROR_PREFIX):
        return message.removeprefix(CUSTOM_ERROR_PREFIX)
    if error_type == "value_error":
        # Kendi mesajlarımız dışında bu hatayı yalnızca EmailStr üretir.
        return "Geçerli bir e-posta adresi olmalı"
    if error_type in VALIDATION_MESSAGES:
        return VALIDATION_MESSAGES[error_type].format_map(error.get("ctx", {}))
    for prefix, prefix_message in VALIDATION_PREFIX_MESSAGES:
        if error_type.startswith(prefix):
            return prefix_message
    return "Geçersiz değer"


def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    headers = (
        {"WWW-Authenticate": "Bearer"}
        if isinstance(exc, AuthenticationError)
        else None
    )
    return _error_response(
        APP_ERROR_STATUS_CODES[type(exc)], exc.message, headers=headers
    )


def handle_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    return _error_response(
        422,
        STATUS_DESCRIPTIONS[422],
        errors=[_to_field_error(error) for error in exc.errors()],
    )


def handle_http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    detail = HTTP_ERROR_MESSAGES.get(exc.status_code, "İstek işlenemedi")
    return _error_response(exc.status_code, detail, headers=exc.headers)


def handle_database_error(_request: Request, exc: Exception) -> JSONResponse:
    # Hata metni sunucu ve kullanıcı adını içerebilir, yalnızca türü loglanır.
    logger.error("Veritabanı hatası: %s", type(exc).__name__)
    return _error_response(503, DatabaseUnavailableError.default_message)


def handle_unexpected_error(_request: Request, _exc: Exception) -> JSONResponse:
    # Ayrıntı yanıta eklenmez, sunucu hatayı ayrıca loglar.
    return _error_response(500, "Beklenmeyen bir hata oluştu")


def register_error_handlers(app: FastAPI) -> None:
    app.exception_handler(AppError)(handle_app_error)
    app.exception_handler(RequestValidationError)(handle_validation_error)
    app.exception_handler(HTTPException)(handle_http_error)
    for database_error in (OperationalError, InterfaceError, PoolTimeoutError):
        app.exception_handler(database_error)(handle_database_error)
    app.exception_handler(Exception)(handle_unexpected_error)
