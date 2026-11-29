from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.core.clock import APP_TIMEZONE
from app.core.rules import SLOT_MINUTES
from app.models import AppointmentStatus
from app.schemas.common import (
    CalendarDate,
    LocalDateTime,
    RecordId,
    RequestModel,
    ResponseModel,
)


class AppointmentCreate(RequestModel):
    """Bitiş saatini ve fiyatı sunucu belirler."""

    barber_id: RecordId
    service_id: RecordId
    starts_at: Annotated[
        AwareDatetime,
        Field(
            description="UTC farkı içermeli",
            examples=["2030-01-07T10:00:00+03:00"],
        ),
    ]

    @field_validator("starts_at")
    @classmethod
    def validate_starts_at(cls, value: datetime) -> datetime:
        try:
            local = value.astimezone(APP_TIMEZONE)
            moment = value.astimezone(UTC)
        except OverflowError:
            raise ValueError("Tarih desteklenen aralığın dışında") from None
        if local.minute % SLOT_MINUTES or local.second or local.microsecond:
            raise ValueError("Başlangıç saati 15 dakikanın katı olmalı")
        return moment


class AppointmentFilters(RequestModel):
    status: AppointmentStatus | None = None
    date_from: CalendarDate | None = None
    date_to: Annotated[
        CalendarDate | None, Field(description="Bu gün de dahildir")
    ] = None
    barber_id: Annotated[
        RecordId | None, Field(description="Yalnızca admin")
    ] = None
    customer_id: Annotated[
        RecordId | None, Field(description="Yalnızca admin")
    ] = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    offset: Annotated[int, Field(ge=0, le=2_147_483_647)] = 0

    @model_validator(mode="after")
    def validate_date_order(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from, date_to değerinden sonra olamaz")
        return self


class AppointmentRead(ResponseModel):
    id: int
    customer_id: int
    barber_id: int
    service_id: int
    starts_at: LocalDateTime
    ends_at: LocalDateTime
    price: Decimal
    status: AppointmentStatus
    cancelled_at: LocalDateTime | None
    created_at: LocalDateTime
