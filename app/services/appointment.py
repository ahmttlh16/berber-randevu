from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy.exc import IntegrityError, OperationalError
from sqlmodel import Session, col, select

from app.core import clock
from app.core.exceptions import (
    ConflictError,
    InvalidRequestError,
    NotFoundError,
    PermissionDeniedError,
)
from app.core.rules import CANCELLATION_NOTICE
from app.models import Appointment, AppointmentStatus, Service, User, UserRole
from app.models.appointment import BARBER_OVERLAP_CONSTRAINT
from app.schemas.appointment import AppointmentCreate, AppointmentFilters
from app.services import availability
from app.services.barber import lock_barber
from app.services.catalog import SERVICE_NOT_FOUND
from app.services.db_errors import is_deadlock, is_exclusion_violation

MAX_CREATE_ATTEMPTS = 3
APPOINTMENT_NOT_FOUND = "Randevu bulunamadı"


def create_appointment(
    session: Session, customer: User, data: AppointmentCreate
) -> Appointment:
    assert customer.id is not None
    customer_id = customer.id
    for _ in range(MAX_CREATE_ATTEMPTS):
        try:
            return _create_once(session, customer_id, data)
        except OperationalError as exc:
            # Çakışan eşzamanlı eklemeler constraint hatası yerine deadlock verebilir.
            session.rollback()
            if not is_deadlock(exc):
                raise
    raise ConflictError("Randevu şu anda oluşturulamadı, lütfen tekrar deneyin")


def _create_once(
    session: Session, customer_id: int, data: AppointmentCreate
) -> Appointment:
    # Kontroller kilitten sonra yapılır, izin ve program bu sırada değişemez.
    barber = lock_barber(session, data.barber_id, shared=True)
    if not barber.is_active:
        raise ConflictError("Berber şu anda randevu kabul etmiyor")
    service = session.get(Service, data.service_id)
    if service is None:
        raise NotFoundError(SERVICE_NOT_FOUND)
    if not service.is_active:
        raise ConflictError("Bu hizmet şu anda verilmiyor")

    now = clock.utc_now()
    if data.starts_at <= now:
        raise InvalidRequestError("Randevu saati geçmişte olamaz")
    day = clock.local_date(data.starts_at)
    availability.ensure_day_is_bookable(day, now)

    slot = availability.Slot(
        data.starts_at,
        data.starts_at + timedelta(minutes=service.duration_minutes),
    )
    schedule = availability.load_day_schedule(session, data.barber_id, day)
    problem = availability.find_slot_problem(schedule, slot)
    if problem is not None:
        raise ConflictError(problem)

    appointment = Appointment(
        customer_id=customer_id,
        barber_id=data.barber_id,
        service_id=data.service_id,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        price=service.price,
    )
    session.add(appointment)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        # Kontrolden sonra başka bir istek aynı saati almış olabilir.
        if is_exclusion_violation(exc, BARBER_OVERLAP_CONSTRAINT):
            raise ConflictError("Seçilen saat dolu") from None
        raise
    session.refresh(appointment)
    return appointment


def list_appointments(
    session: Session, user: User, filters: AppointmentFilters
) -> Sequence[Appointment]:
    query = select(Appointment)
    if user.role == UserRole.ADMIN:
        if filters.barber_id is not None:
            query = query.where(Appointment.barber_id == filters.barber_id)
        if filters.customer_id is not None:
            query = query.where(Appointment.customer_id == filters.customer_id)
    else:
        if filters.barber_id is not None or filters.customer_id is not None:
            raise PermissionDeniedError(
                "barber_id ve customer_id filtrelerini yalnızca admin kullanabilir"
            )
        query = query.where(Appointment.customer_id == user.id)

    if filters.status is not None:
        query = query.where(Appointment.status == filters.status)
    if filters.date_from is not None:
        query = query.where(
            Appointment.starts_at >= clock.local_datetime(filters.date_from)
        )
    if filters.date_to is not None:
        next_day = filters.date_to + timedelta(days=1)
        query = query.where(Appointment.starts_at < clock.local_datetime(next_day))

    return session.exec(
        query.order_by(col(Appointment.starts_at), col(Appointment.id))
        .offset(filters.offset)
        .limit(filters.limit)
    ).all()


def get_appointment(
    session: Session, user: User, appointment_id: int
) -> Appointment:
    return _find_appointment(session, user, appointment_id, lock=False)


def cancel_appointment(
    session: Session, user: User, appointment_id: int
) -> Appointment:
    # Satır kilitlenir, aynı anda gelen iki iptalden yalnızca biri başarılı olur.
    appointment = _find_appointment(session, user, appointment_id, lock=True)
    now = clock.utc_now()
    if appointment.status == AppointmentStatus.CANCELLED:
        raise ConflictError("Randevu zaten iptal edilmiş")
    if appointment.starts_at <= now:
        raise ConflictError("Başlamış randevu iptal edilemez")
    if (
        user.role != UserRole.ADMIN
        and appointment.starts_at - now < CANCELLATION_NOTICE
    ):
        raise ConflictError("Randevu, başlangıcına en az 2 saat kala iptal edilebilir")

    appointment.status = AppointmentStatus.CANCELLED
    appointment.cancelled_at = now
    session.commit()
    session.refresh(appointment)
    return appointment


def _find_appointment(
    session: Session, user: User, appointment_id: int, *, lock: bool
) -> Appointment:
    """Başkasının randevusunun varlığını belli etmemek için o da bulunamadı sayılır."""
    query = select(Appointment).where(Appointment.id == appointment_id)
    if user.role != UserRole.ADMIN:
        query = query.where(Appointment.customer_id == user.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    appointment = session.exec(query).first()
    if appointment is None:
        raise NotFoundError(APPOINTMENT_NOT_FOUND)
    return appointment
