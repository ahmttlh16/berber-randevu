from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlmodel import Session

from app.core import clock
from app.models import (
    Appointment,
    AppointmentStatus,
    Barber,
    Service,
    User,
    UserRole,
    WorkingHour,
)

# 7 Ocak 2030 Pazartesi, İstanbul'da 09:00
NOW = datetime(2030, 1, 7, 6, 0, tzinfo=UTC)
MONDAY = date(2030, 1, 7)
NEXT_MONDAY = date(2030, 1, 14)


@dataclass(frozen=True)
class Shop:
    """Pazartesi 09:00-13:00 ve 14:00-19:00 çalışan berber ve 30 dakikalık hizmet."""

    barber_id: int
    service_id: int


def record_id(record: User | Barber | Service | Appointment) -> int:
    assert record.id is not None
    return record.id


def add_shop(session: Session) -> Shop:
    barber = Barber(
        full_name="Randevu Berberi",
        working_hours=[
            WorkingHour(weekday=0, start_time=time(9), end_time=time(13)),
            WorkingHour(weekday=0, start_time=time(14), end_time=time(19)),
        ],
    )
    service = Service(
        name=f"Hizmet {uuid4()}", duration_minutes=30, price=Decimal("100.00")
    )
    session.add_all([barber, service])
    session.flush()
    shop = Shop(record_id(barber), record_id(service))
    session.commit()
    return shop


def add_user(session: Session, role: UserRole = UserRole.CUSTOMER) -> int:
    user = User(
        email=f"{uuid4()}@example.com",
        full_name="Test Kullanıcısı",
        phone="05550000000",
        hashed_password="girişte kullanılmaz",
        role=role,
    )
    session.add(user)
    session.flush()
    user_id = record_id(user)
    session.commit()
    return user_id


def build_appointment(
    shop: Shop,
    customer_id: int,
    starts_at: datetime,
    status: AppointmentStatus = AppointmentStatus.CONFIRMED,
) -> Appointment:
    return Appointment(
        customer_id=customer_id,
        barber_id=shop.barber_id,
        service_id=shop.service_id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=30),
        price=Decimal("100.00"),
        status=status,
        cancelled_at=NOW if status == AppointmentStatus.CANCELLED else None,
    )


def add_appointment(
    session: Session,
    shop: Shop,
    customer_id: int,
    starts_at: datetime,
    status: AppointmentStatus = AppointmentStatus.CONFIRMED,
) -> int:
    appointment = build_appointment(shop, customer_id, starts_at, status)
    session.add(appointment)
    session.flush()
    appointment_id = record_id(appointment)
    session.commit()
    return appointment_id


def at(hour: int, minute: int = 0, day: date = NEXT_MONDAY) -> datetime:
    """İstanbul saatiyle verilen anı döndürür."""
    return clock.local_datetime(day, time(hour, minute))


def booking_body(shop: Shop, starts_at: datetime) -> dict[str, int | str]:
    return {
        "barber_id": shop.barber_id,
        "service_id": shop.service_id,
        "starts_at": starts_at.isoformat(),
    }
