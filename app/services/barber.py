from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlmodel import Session, col, delete, select

from app.core import clock
from app.core.exceptions import ConflictError, NotFoundError
from app.models import (
    Appointment,
    AppointmentStatus,
    Barber,
    TimeOff,
    WorkingHour,
)
from app.schemas.barber import (
    BarberCreate,
    BarberUpdate,
    TimeOffCreate,
    WorkingHoursReplace,
)

BARBER_NOT_FOUND = "Berber bulunamadı"


def list_barbers(
    session: Session, include_inactive: bool = False
) -> Sequence[Barber]:
    query = select(Barber).order_by(col(Barber.full_name), col(Barber.id))
    if not include_inactive:
        query = query.where(col(Barber.is_active).is_(True))
    return session.exec(query).all()


def get_active_barber(session: Session, barber_id: int) -> Barber:
    barber = session.get(Barber, barber_id)
    if barber is None or not barber.is_active:
        raise NotFoundError(BARBER_NOT_FOUND)
    return barber


def create_barber(session: Session, data: BarberCreate) -> Barber:
    barber = Barber(full_name=data.full_name)
    session.add(barber)
    session.commit()
    session.refresh(barber)
    return barber


def update_barber(session: Session, barber_id: int, data: BarberUpdate) -> Barber:
    barber = lock_barber(session, barber_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(barber, field, value)
    session.commit()
    session.refresh(barber)
    return barber


def deactivate_barber(session: Session, barber_id: int) -> None:
    barber = lock_barber(session, barber_id)
    if _has_future_appointment(session, barber_id):
        raise ConflictError("Gelecek randevusu olan berber pasifleştirilemez")
    barber.is_active = False
    session.commit()


def replace_working_hours(
    session: Session, barber_id: int, data: WorkingHoursReplace
) -> Barber:
    """Haftalık programı değiştirir. Mevcut randevular etkilenmez."""
    barber = lock_barber(session, barber_id)
    # Eski satırlar önce silinir, yoksa yeni satırlar unique constraint'e takılabilir.
    session.exec(delete(WorkingHour).where(col(WorkingHour.barber_id) == barber_id))
    session.add_all(
        WorkingHour(barber_id=barber_id, **interval.model_dump())
        for interval in data.intervals
    )
    session.commit()
    session.refresh(barber)
    return barber


def list_time_offs(session: Session, barber_id: int) -> Sequence[TimeOff]:
    if session.get(Barber, barber_id) is None:
        raise NotFoundError(BARBER_NOT_FOUND)
    return session.exec(
        select(TimeOff)
        .where(TimeOff.barber_id == barber_id)
        .order_by(col(TimeOff.start_date), col(TimeOff.id))
    ).all()


def add_time_off(
    session: Session, barber_id: int, data: TimeOffCreate
) -> TimeOff:
    lock_barber(session, barber_id)
    if _has_future_appointment(
        session,
        barber_id,
        from_time=clock.local_datetime(data.start_date),
        until_time=clock.local_datetime(data.end_date + timedelta(days=1)),
    ):
        raise ConflictError("Bu tarihlerde berberin randevusu var")
    time_off = TimeOff(barber_id=barber_id, **data.model_dump())
    session.add(time_off)
    session.commit()
    session.refresh(time_off)
    return time_off


def delete_time_off(session: Session, barber_id: int, time_off_id: int) -> None:
    lock_barber(session, barber_id)
    time_off = session.get(TimeOff, time_off_id)
    if time_off is None or time_off.barber_id != barber_id:
        raise NotFoundError("İzin bulunamadı")
    session.delete(time_off)
    session.commit()


def lock_barber(
    session: Session, barber_id: int, *, shared: bool = False
) -> Barber:
    """Berber satırını transaction sonuna kadar kilitler.

    Randevu oluşturma paylaşımlı kilit (FOR SHARE), yönetim işlemleri FOR UPDATE
    kullanır. Randevular birbirini değil, yalnızca yönetim işlemlerini bekler.
    """
    barber = session.exec(
        select(Barber)
        .where(Barber.id == barber_id)
        .with_for_update(read=shared)
        .execution_options(populate_existing=True)
    ).first()
    if barber is None:
        raise NotFoundError(BARBER_NOT_FOUND)
    return barber


def _has_future_appointment(
    session: Session,
    barber_id: int,
    from_time: datetime | None = None,
    until_time: datetime | None = None,
) -> bool:
    query = select(Appointment.id).where(
        Appointment.barber_id == barber_id,
        Appointment.status == AppointmentStatus.CONFIRMED,
        Appointment.starts_at > clock.utc_now(),
    )
    if from_time is not None:
        query = query.where(Appointment.ends_at > from_time)
    if until_time is not None:
        query = query.where(Appointment.starts_at < until_time)
    return session.exec(query.limit(1)).first() is not None
