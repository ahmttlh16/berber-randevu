from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint
from sqlmodel import Field, Relationship

from app.models.base import BaseTable

if TYPE_CHECKING:
    from app.models.appointment import Appointment


class Service(BaseTable, table=True):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint(
            "duration_minutes BETWEEN 5 AND 480", name="duration_range"
        ),
        CheckConstraint("price >= 0", name="price_non_negative"),
    )

    name: str = Field(max_length=100, unique=True)
    duration_minutes: int
    price: Decimal = Field(max_digits=10, decimal_places=2)
    is_active: bool = Field(default=True)

    appointments: list["Appointment"] = Relationship(
        back_populates="service", passive_deletes="all"
    )
