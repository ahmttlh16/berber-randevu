from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint
from sqlmodel import Field, Relationship

from app.models.base import BaseTable, varchar_enum

if TYPE_CHECKING:
    from app.models.appointment import Appointment


class UserRole(StrEnum):
    CUSTOMER = "customer"
    ADMIN = "admin"


class User(BaseTable, table=True):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        CheckConstraint("role IN ('customer', 'admin')", name="role_valid"),
    )

    email: str = Field(max_length=254, unique=True)
    full_name: str = Field(max_length=100)
    phone: str = Field(max_length=20)
    hashed_password: str = Field(max_length=255)
    role: UserRole = Field(
        default=UserRole.CUSTOMER, sa_type=varchar_enum(UserRole)
    )
    is_active: bool = Field(default=True)

    appointments: list["Appointment"] = Relationship(
        back_populates="customer", passive_deletes="all"
    )
