from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Index
from sqlmodel import Field, Relationship

from app.models.barber import Barber
from app.models.base import BaseTable, varchar_enum
from app.models.service import Service
from app.models.user import User

# Constraint migration'da elle tanımlıdır, servisler çakışmayı bu adla tanır.
BARBER_OVERLAP_CONSTRAINT = "ex_appointments_barber_overlap"


class AppointmentStatus(StrEnum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class Appointment(BaseTable, table=True):
    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint("starts_at < ends_at", name="time_order"),
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint(
            "status IN ('confirmed', 'cancelled')", name="status_valid"
        ),
        CheckConstraint(
            "(status = 'cancelled') = (cancelled_at IS NOT NULL)",
            name="cancelled_at_matches_status",
        ),
        Index(None, "customer_id", "starts_at"),
        Index(None, "barber_id", "starts_at"),
    )

    customer_id: int = Field(foreign_key="users.id", ondelete="RESTRICT")
    barber_id: int = Field(foreign_key="barbers.id", ondelete="RESTRICT")
    service_id: int = Field(foreign_key="services.id", ondelete="RESTRICT")
    starts_at: datetime = Field(sa_type=DateTime(timezone=True))
    ends_at: datetime = Field(sa_type=DateTime(timezone=True))
    # Randevu alındığı andaki fiyat, hizmetin fiyatı değişse de aynı kalır.
    price: Decimal = Field(max_digits=10, decimal_places=2)
    status: AppointmentStatus = Field(
        default=AppointmentStatus.CONFIRMED,
        sa_type=varchar_enum(AppointmentStatus),
    )
    cancelled_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=True)
    )

    customer: User = Relationship(back_populates="appointments")
    barber: Barber = Relationship(back_populates="appointments")
    service: Service = Relationship(back_populates="appointments")
