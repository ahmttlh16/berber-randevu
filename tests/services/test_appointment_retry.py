from datetime import datetime

import pytest
from psycopg.errors import AdminShutdown, DeadlockDetected
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, select

from app.core import clock
from app.core.exceptions import ConflictError
from app.models import Appointment, User
from app.schemas.appointment import AppointmentCreate
from app.services import appointment as appointment_service
from tests.factories import NOW, add_shop, add_user, at


class FailingAttempts:
    """İlk denemelerde verilen hatayı fırlatır, sonra gerçek işlemi çalıştırır."""

    def __init__(self, failures: int, error: Exception) -> None:
        self.calls = 0
        self._failures = failures
        self._error = error
        self._original = appointment_service._create_once

    def __call__(
        self, session: Session, customer_id: int, data: AppointmentCreate
    ) -> Appointment:
        self.calls += 1
        if self.calls <= self._failures:
            raise OperationalError("INSERT", {}, self._error)
        return self._original(session, customer_id, data)


def create(session: Session, starts_at: datetime) -> Appointment:
    shop = add_shop(session)
    customer = session.get(User, add_user(session))
    assert customer is not None
    data = AppointmentCreate(
        barber_id=shop.barber_id, service_id=shop.service_id, starts_at=starts_at
    )
    return appointment_service.create_appointment(session, customer, data)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clock, "utc_now", lambda: NOW)


def test_deadlock_is_retried(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts = FailingAttempts(2, DeadlockDetected())
    monkeypatch.setattr(appointment_service, "_create_once", attempts)
    assert create(session, at(10)).id is not None
    assert attempts.calls == 3


def test_deadlock_retries_are_limited(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts = FailingAttempts(10, DeadlockDetected())
    monkeypatch.setattr(appointment_service, "_create_once", attempts)
    with pytest.raises(ConflictError):
        create(session, at(10))
    assert attempts.calls == appointment_service.MAX_CREATE_ATTEMPTS
    assert session.exec(select(Appointment)).all() == []


def test_other_database_errors_are_not_retried(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts = FailingAttempts(1, AdminShutdown())
    monkeypatch.setattr(appointment_service, "_create_once", attempts)
    with pytest.raises(OperationalError):
        create(session, at(10))
    assert attempts.calls == 1
