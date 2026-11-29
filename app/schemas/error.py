from pydantic import BaseModel


class FieldError(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    """Bütün hata yanıtlarının ortak biçimi."""

    detail: str
    # Yalnızca alan doğrulama hatalarında (422) bulunur.
    errors: list[FieldError] | None = None
