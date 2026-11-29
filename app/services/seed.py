from dataclasses import dataclass
from datetime import time
from decimal import Decimal

from sqlmodel import Session, select

from app.core.exceptions import ConflictError
from app.models import Barber, Service, User, UserRole, WorkingHour
from app.schemas.user import UserCreate
from app.services.auth import build_user


@dataclass(frozen=True)
class BarberSeed:
    full_name: str
    weekdays: tuple[int, ...]  # 0 = Pazartesi, 6 = Pazar
    intervals: tuple[tuple[time, time], ...]


BARBERS = (
    BarberSeed(
        "Mehmet Yılmaz",
        (0, 1, 2, 3, 4, 5),
        ((time(9), time(13)), (time(14), time(19))),
    ),
    BarberSeed(
        "Ali Demir",
        (1, 2, 3, 4, 5, 6),
        ((time(10), time(14)), (time(15), time(20))),
    ),
)

# Ad, süre (dakika), örnek fiyat (TL)
SERVICES = (
    ("Saç kesimi", 30, Decimal("400.00")),
    ("Sakal", 15, Decimal("200.00")),
    ("Saç + sakal", 45, Decimal("550.00")),
)


def seed_database(session: Session, admin: UserCreate) -> list[str]:
    """Eksik başlangıç verilerini tek transaction'da ekler, var olanlara dokunmaz.

    Eklenen kayıtların açıklamalarını döndürür.
    """
    added: list[str] = []

    existing_user = session.exec(
        select(User).where(User.email == admin.email)
    ).first()
    if existing_user is None:
        session.add(build_user(admin, UserRole.ADMIN))
        added.append("Admin kullanıcı")
    elif existing_user.role != UserRole.ADMIN:
        # Bu hesabı başkası açmış olabilir, admin yapmak ona yetki verirdi.
        raise ConflictError("ADMIN_EMAIL bir müşteri hesabına ait, başka adres seçin")

    for item in BARBERS:
        if session.exec(
            select(Barber).where(Barber.full_name == item.full_name)
        ).first():
            continue
        session.add(
            Barber(
                full_name=item.full_name,
                working_hours=[
                    WorkingHour(weekday=weekday, start_time=start, end_time=end)
                    for weekday in item.weekdays
                    for start, end in item.intervals
                ],
            )
        )
        added.append(f"Berber ve çalışma saatleri: {item.full_name}")

    for name, duration_minutes, price in SERVICES:
        if session.exec(select(Service).where(Service.name == name)).first():
            continue
        session.add(
            Service(name=name, duration_minutes=duration_minutes, price=price)
        )
        added.append(f"Hizmet: {name}")

    session.commit()
    return added
