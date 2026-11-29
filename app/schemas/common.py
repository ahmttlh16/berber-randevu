from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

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
