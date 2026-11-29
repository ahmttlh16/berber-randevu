from typing import Annotated

from pydantic import EmailStr, Field, SecretStr, StringConstraints, field_validator

from app.models import UserRole
from app.schemas.common import (
    LocalDateTime,
    NameStr,
    RequestModel,
    ResponseModel,
)

PhoneStr = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=20, pattern=r"^\+?[0-9 ()-]{7,20}$"
    ),
]


class UserCreate(RequestModel):
    email: EmailStr
    full_name: NameStr
    phone: PhoneStr
    password: Annotated[SecretStr, Field(min_length=8, max_length=128)]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class UserRead(ResponseModel):
    id: int
    email: str
    full_name: str
    phone: str
    role: UserRole
    created_at: LocalDateTime
