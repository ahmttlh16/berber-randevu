from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, Relationship

from app.models.base import BaseTable

if TYPE_CHECKING:
    from app.models.appointment import Appointment


class Barber(BaseTable, table=True):
    __tablename__ = "barbers"

    full_name: str = Field(max_length=100)
    is_active: bool = Field(default=True)

    working_hours: list["WorkingHour"] = Relationship(
        back_populates="barber",
        cascade_delete=True,
        passive_deletes=True,
        sa_relationship_kwargs={
            "order_by": "(WorkingHour.weekday, WorkingHour.start_time)"
        },
    )
    time_offs: list["TimeOff"] = Relationship(
        back_populates="barber", cascade_delete=True, passive_deletes=True
    )
    appointments: list["Appointment"] = Relationship(
        back_populates="barber", passive_deletes="all"
    )


class WorkingHour(BaseTable, table=True):
    """Bir günlük çalışma aralığı. Mola için aynı güne birden fazla aralık eklenir."""

    __tablename__ = "working_hours"
    __table_args__ = (
        UniqueConstraint("barber_id", "weekday", "start_time"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("start_time < end_time", name="time_order"),
    )

    barber_id: int = Field(foreign_key="barbers.id", ondelete="CASCADE")
    weekday: int  # 0 = Pazartesi, 6 = Pazar
    # Saatler Europe/Istanbul saatine göredir.
    start_time: time
    end_time: time

    barber: Barber = Relationship(back_populates="working_hours")


class TimeOff(BaseTable, table=True):
    """Tam gün izin. Başlangıç ve bitiş günleri izne dahildir."""

    __tablename__ = "time_offs"
    __table_args__ = (
        CheckConstraint("start_date <= end_date", name="date_order"),
    )

    barber_id: int = Field(
        foreign_key="barbers.id", ondelete="CASCADE", index=True
    )
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=255)

    barber: Barber = Relationship(back_populates="time_offs")
