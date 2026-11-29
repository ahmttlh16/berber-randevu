"""Boş saat listesinin ve randevu oluşturmanın ortak uygunluk kuralları."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlmodel import Session, col, select

from app.core import clock
from app.core.exceptions import InvalidRequestError
from app.core.rules import MAX_ADVANCE_DAYS, SLOT_MINUTES
from app.models import Appointment, AppointmentStatus, TimeOff, WorkingHour
from app.services.barber import get_active_barber
from app.services.catalog import get_active_service

SLOT_TAKEN = "Seçilen saat dolu"


@dataclass(frozen=True)
class Slot:
    starts_at: datetime
    ends_at: datetime

    def contains(self, other: "Slot") -> bool:
        return self.starts_at <= other.starts_at and other.ends_at <= self.ends_at

    def overlaps(self, other: "Slot") -> bool:
        return self.starts_at < other.ends_at and other.starts_at < self.ends_at


@dataclass(frozen=True)
class DaySchedule:
    has_time_off: bool
    working: tuple[Slot, ...]
    booked: tuple[Slot, ...]


def ensure_day_is_bookable(day: date, now: datetime) -> None:
    today = clock.local_date(now)
    if day < today:
        raise InvalidRequestError("Geçmiş bir tarih seçilemez")
    if (day - today).days > MAX_ADVANCE_DAYS:
        raise InvalidRequestError(
            f"En fazla {MAX_ADVANCE_DAYS} gün sonrası seçilebilir"
        )


def load_day_schedule(session: Session, barber_id: int, day: date) -> DaySchedule:
    time_off_id = session.exec(
        select(TimeOff.id)
        .where(
            TimeOff.barber_id == barber_id,
            TimeOff.start_date <= day,
            TimeOff.end_date >= day,
        )
        .limit(1)
    ).first()
    hours = session.exec(
        select(WorkingHour.start_time, WorkingHour.end_time)
        .where(
            WorkingHour.barber_id == barber_id,
            WorkingHour.weekday == day.weekday(),
        )
        .order_by(col(WorkingHour.start_time))
    ).all()
    booked = session.exec(
        select(Appointment.starts_at, Appointment.ends_at).where(
            Appointment.barber_id == barber_id,
            Appointment.status == AppointmentStatus.CONFIRMED,
            Appointment.starts_at < clock.local_datetime(day + timedelta(days=1)),
            Appointment.ends_at > clock.local_datetime(day),
        )
    ).all()
    return DaySchedule(
        has_time_off=time_off_id is not None,
        working=tuple(
            Slot(clock.local_datetime(day, start), clock.local_datetime(day, end))
            for start, end in hours
        ),
        booked=tuple(Slot(start, end) for start, end in booked),
    )


def find_slot_problem(schedule: DaySchedule, slot: Slot) -> str | None:
    """Saat uygun değilse nedenini, uygunsa None döndürür."""
    if schedule.has_time_off:
        return "Berber bu tarihte izinli"
    if not any(interval.contains(slot) for interval in schedule.working):
        return "Seçilen saat berberin çalışma saatlerine uymuyor"
    if any(booked.overlaps(slot) for booked in schedule.booked):
        return SLOT_TAKEN
    return None


def list_available_slots(
    session: Session, barber_id: int, service_id: int, day: date
) -> list[Slot]:
    now = clock.utc_now()
    ensure_day_is_bookable(day, now)
    get_active_barber(session, barber_id)
    service = get_active_service(session, service_id)

    duration = timedelta(minutes=service.duration_minutes)
    schedule = load_day_schedule(session, barber_id, day)
    slots: list[Slot] = []
    for interval in schedule.working:
        starts_at = interval.starts_at
        while starts_at + duration <= interval.ends_at:
            slot = Slot(starts_at, starts_at + duration)
            if starts_at > now and find_slot_problem(schedule, slot) is None:
                slots.append(slot)
            starts_at += timedelta(minutes=SLOT_MINUTES)
    return slots
