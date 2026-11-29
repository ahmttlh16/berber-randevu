from datetime import date, time
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, field_validator, model_validator

from app.schemas.common import NameStr, RequestModel, ResponseModel

SLOT_MINUTES = 15

TimeOffDate = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]
ReasonStr = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=255, pattern=r"^[^\x00-\x1f]*$"
    ),
]


class BarberCreate(RequestModel):
    full_name: NameStr


class BarberUpdate(RequestModel):
    """Gönderilmeyen veya null olan alanlar değişmez. Pasifleştirme DELETE ile yapılır."""

    full_name: NameStr | None = None
    is_active: Literal[True] | None = None


class WorkingHourInput(RequestModel):
    weekday: Annotated[int, Field(ge=0, le=6, description="0 = Pazartesi, 6 = Pazar")]
    start_time: time
    end_time: time

    @field_validator("start_time", "end_time")
    @classmethod
    def validate_time(cls, value: time) -> time:
        if value.tzinfo is not None:
            raise ValueError("Saat, UTC farkı olmadan yazılmalı (ör. 09:00)")
        if value.minute % SLOT_MINUTES or value.second or value.microsecond:
            raise ValueError("Saat 15 dakikanın katı olmalı")
        return value

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        if self.start_time >= self.end_time:
            raise ValueError("Başlangıç saati bitiş saatinden önce olmalı")
        return self


class WorkingHoursReplace(RequestModel):
    """Haftalık programın tamamı. Listede olmayan günlerde berber çalışmaz."""

    intervals: Annotated[list[WorkingHourInput], Field(max_length=100)]

    @model_validator(mode="after")
    def validate_overlaps(self) -> Self:
        ordered = sorted(self.intervals, key=lambda i: (i.weekday, i.start_time))
        for previous, current in zip(ordered, ordered[1:]):
            if (
                previous.weekday == current.weekday
                and current.start_time < previous.end_time
            ):
                raise ValueError("Aynı gündeki çalışma aralıkları çakışamaz")
        return self


class WorkingHourRead(ResponseModel):
    weekday: int
    start_time: time
    end_time: time


class BarberRead(ResponseModel):
    id: int
    full_name: str
    is_active: bool


class BarberDetail(BarberRead):
    working_hours: list[WorkingHourRead]


class TimeOffCreate(RequestModel):
    start_date: TimeOffDate
    end_date: TimeOffDate
    reason: ReasonStr | None = None

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        if self.start_date > self.end_date:
            raise ValueError("Başlangıç tarihi bitiş tarihinden sonra olamaz")
        return self


class TimeOffRead(ResponseModel):
    id: int
    barber_id: int
    start_date: date
    end_date: date
    reason: str | None
