import datetime as dt

from app.schemas.common import LocalDateTime, ResponseModel


class SlotRead(ResponseModel):
    starts_at: LocalDateTime
    ends_at: LocalDateTime


class AvailabilityRead(ResponseModel):
    barber_id: int
    service_id: int
    date: dt.date
    slots: list[SlotRead]
