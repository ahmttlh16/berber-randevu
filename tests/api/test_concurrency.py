"""Ayrı bağlantılar ve gerçek commit kullanan eşzamanlılık testleri."""

import time
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from threading import Barrier, Event, Lock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlmodel import Session, col, delete, select

from app.core import clock
from app.core.config import get_settings
from app.main import app
from app.models import (
    Appointment,
    AppointmentStatus,
    Barber,
    Service,
    TimeOff,
    User,
    UserRole,
)
from app.services import availability
from app.services import barber as barber_service
from tests.conftest import Headers, auth_headers
from tests.db_guard import database_identity, get_safe_test_url
from tests.factories import (
    NOW,
    Shop,
    add_appointment,
    add_shop,
    add_user,
    at,
    booking_body,
)

TIMEOUT = 30
APPOINTMENTS_URL = "/api/v1/appointments"


@dataclass(frozen=True)
class CommittedData:
    shop: Shop
    customer_id: int
    admin_id: int


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clock, "utc_now", lambda: NOW)


@pytest.fixture
def data(engine: Engine) -> Generator[CommittedData, None, None]:
    """Gerçekten commit edilen verileri ekler, sonunda yalnızca onları siler."""
    safe_identity = database_identity(get_safe_test_url(get_settings()))
    assert (database_identity(engine.url) == safe_identity) is True

    with Session(engine) as session:
        shop = add_shop(session)
        user_ids: list[int] = []
        try:
            for role in (UserRole.CUSTOMER, UserRole.ADMIN):
                user_ids.append(add_user(session, role))
            yield CommittedData(shop, user_ids[0], user_ids[1])
        finally:
            session.rollback()
            session.exec(
                delete(Appointment).where(
                    col(Appointment.barber_id) == shop.barber_id
                )
            )
            # Çalışma saatleri ve izinler berberle birlikte silinir.
            session.exec(delete(Barber).where(col(Barber.id) == shop.barber_id))
            session.exec(delete(Service).where(col(Service.id) == shop.service_id))
            session.exec(delete(User).where(col(User.id).in_(user_ids)))
            session.commit()


def post(
    path: str, headers: Headers, body: dict[str, int | str] | None = None
) -> int:
    # get_session değiştirilmez: her istek test engine'inden ayrı bağlantı alır.
    return TestClient(app).post(path, json=body, headers=headers).status_code


def wait_for_blocked_queries(engine: Engine, expected: int) -> None:
    """Veritabanında kilit bekleyen sorgu sayısı beklenen değere ulaşana kadar bekler."""
    query = text(
        "SELECT count(*) FROM pg_stat_activity "
        "WHERE datname = current_database() AND wait_event_type = 'Lock'"
    )
    deadline = time.monotonic() + TIMEOUT
    with engine.connect().execution_options(
        isolation_level="AUTOCOMMIT"
    ) as connection:
        while time.monotonic() < deadline:
            blocked = connection.scalar(query)
            if blocked is not None and blocked >= expected:
                return
            time.sleep(0.1)
    pytest.fail("Beklenen kilit oluşmadı")


def count_confirmed(engine: Engine, shop: Shop) -> int:
    with Session(engine) as session:
        return len(
            session.exec(
                select(Appointment.id).where(
                    Appointment.barber_id == shop.barber_id,
                    Appointment.status == AppointmentStatus.CONFIRMED,
                )
            ).all()
        )


@pytest.mark.parametrize("minutes", [(0, 0, 0, 0), (0, 15, 0, 15)])
def test_only_one_concurrent_booking_succeeds(
    engine: Engine,
    data: CommittedData,
    monkeypatch: pytest.MonkeyPatch,
    minutes: tuple[int, ...],
) -> None:
    """Bütün istekler ön kontrolü geçer, çakışmayı veritabanı engeller."""
    original = availability.find_slot_problem
    barrier = Barrier(len(minutes))
    lock = Lock()
    first_results: list[str | None] = []

    def synchronized_check(
        schedule: availability.DaySchedule, slot: availability.Slot
    ) -> str | None:
        problem = original(schedule, slot)
        with lock:
            # Deadlock sonrası yeniden denemeler bariyerde beklemez.
            is_first_round = len(first_results) < len(minutes)
            if is_first_round:
                first_results.append(problem)
        if is_first_round:
            barrier.wait(TIMEOUT)
        return problem

    monkeypatch.setattr(availability, "find_slot_problem", synchronized_check)
    headers = auth_headers(data.customer_id)

    def book(starts_at: datetime) -> int:
        return post(APPOINTMENTS_URL, headers, booking_body(data.shop, starts_at))

    with ThreadPoolExecutor(len(minutes)) as executor:
        statuses = list(executor.map(book, [at(10, minute) for minute in minutes]))

    assert first_results == [None] * len(minutes)
    assert sorted(statuses) == [201] + [409] * (len(minutes) - 1)
    assert count_confirmed(engine, data.shop) == 1


def test_adjacent_concurrent_bookings_both_succeed(
    engine: Engine, data: CommittedData
) -> None:
    headers = auth_headers(data.customer_id)

    def book(starts_at: datetime) -> int:
        return post(APPOINTMENTS_URL, headers, booking_body(data.shop, starts_at))

    with ThreadPoolExecutor(2) as executor:
        statuses = list(executor.map(book, [at(10), at(10, 30)]))

    assert statuses == [201, 201]
    assert count_confirmed(engine, data.shop) == 2


def test_time_off_waits_for_booking_in_progress(
    engine: Engine, data: CommittedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = availability.find_slot_problem
    checked, release = Event(), Event()

    def paused_check(
        schedule: availability.DaySchedule, slot: availability.Slot
    ) -> str | None:
        problem = original(schedule, slot)
        checked.set()
        assert release.wait(TIMEOUT)
        return problem

    monkeypatch.setattr(availability, "find_slot_problem", paused_check)
    with ThreadPoolExecutor(2) as executor:
        try:
            booking = executor.submit(
                post,
                APPOINTMENTS_URL,
                auth_headers(data.customer_id),
                booking_body(data.shop, at(10)),
            )
            assert checked.wait(TIMEOUT)
            time_off = executor.submit(
                post,
                f"/api/v1/barbers/{data.shop.barber_id}/time-off",
                auth_headers(data.admin_id),
                {"start_date": "2030-01-14", "end_date": "2030-01-14"},
            )
            wait_for_blocked_queries(engine, 1)
        finally:
            release.set()
        assert booking.result(TIMEOUT) == 201
        assert time_off.result(TIMEOUT) == 409


def test_booking_waits_for_time_off_in_progress(
    engine: Engine, data: CommittedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = barber_service._has_future_appointment
    checked, release = Event(), Event()

    def paused_check(
        session: Session,
        barber_id: int,
        from_time: datetime | None = None,
        until_time: datetime | None = None,
    ) -> bool:
        result = original(session, barber_id, from_time, until_time)
        checked.set()
        assert release.wait(TIMEOUT)
        return result

    monkeypatch.setattr(barber_service, "_has_future_appointment", paused_check)
    with ThreadPoolExecutor(2) as executor:
        try:
            time_off = executor.submit(
                post,
                f"/api/v1/barbers/{data.shop.barber_id}/time-off",
                auth_headers(data.admin_id),
                {"start_date": "2030-01-14", "end_date": "2030-01-14"},
            )
            assert checked.wait(TIMEOUT)
            booking = executor.submit(
                post,
                APPOINTMENTS_URL,
                auth_headers(data.customer_id),
                booking_body(data.shop, at(10)),
            )
            wait_for_blocked_queries(engine, 1)
        finally:
            release.set()
        assert time_off.result(TIMEOUT) == 201
        assert booking.result(TIMEOUT) == 409

    assert count_confirmed(engine, data.shop) == 0
    with Session(engine) as session:
        time_offs = session.exec(
            select(TimeOff.id).where(TimeOff.barber_id == data.shop.barber_id)
        ).all()
    assert len(time_offs) == 1


def test_only_one_concurrent_cancellation_succeeds(
    engine: Engine, data: CommittedData
) -> None:
    with Session(engine) as session:
        appointment_id = add_appointment(
            session, data.shop, data.customer_id, at(10)
        )
    path = f"{APPOINTMENTS_URL}/{appointment_id}/cancel"
    headers = auth_headers(data.customer_id)

    with ThreadPoolExecutor(2) as executor, Session(engine) as locker:
        try:
            # İki iptal de satır kilidinde bekletilir, sonra birlikte bırakılır.
            locker.exec(
                select(Appointment.id)
                .where(Appointment.id == appointment_id)
                .with_for_update()
            ).one()
            requests = [executor.submit(post, path, headers) for _ in range(2)]
            wait_for_blocked_queries(engine, 2)
        finally:
            locker.rollback()
        statuses = [request.result(TIMEOUT) for request in requests]

    assert sorted(statuses) == [200, 409]
    assert count_confirmed(engine, data.shop) == 0
