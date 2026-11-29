from datetime import date, datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from app.core.clock import APP_TIMEZONE

# Üst sınır, PostgreSQL INTEGER sütununun sınırıdır.
RecordId = Annotated[int, Field(ge=1, le=2_147_483_647)]
# Sınırlar, gün hesaplarının desteklenen tarih aralığından taşmasını önler.
CalendarDate = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]
# Yanıtlardaki anlar İstanbul saatiyle ve UTC farkıyla (+03:00) gösterilir.
LocalDateTime = Annotated[
    datetime, AfterValidator(lambda value: value.astimezone(APP_TIMEZONE))
]

# Kontrol karakterlerine izin verilmez, PostgreSQL NUL karakterini saklayamaz.
NameStr = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[^\x00-\x1f]+$",
    ),
]


class RequestModel(BaseModel):
    """Bilinmeyen alanları reddeder, örneğin kayıt isteğindeki `role`."""

    model_config = ConfigDict(extra="forbid")


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
