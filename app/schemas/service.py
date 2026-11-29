from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import NameStr, RequestModel, ResponseModel

DurationMinutes = Annotated[int, Field(ge=5, le=480)]
Price = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class ServiceCreate(RequestModel):
    name: NameStr
    duration_minutes: DurationMinutes
    price: Price


class ServiceUpdate(RequestModel):
    """Gönderilmeyen veya null olan alanlar değişmez. Pasifleştirme DELETE ile yapılır."""

    name: NameStr | None = None
    duration_minutes: DurationMinutes | None = None
    price: Price | None = None
    is_active: Literal[True] | None = None


class ServiceRead(ResponseModel):
    id: int
    name: str
    duration_minutes: int
    price: Decimal
    is_active: bool
