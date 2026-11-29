from datetime import date, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core import clock
from app.models import (
    AppointmentStatus,
    Barber,
    Service,
    TimeOff,
    WorkingHour,
)
from tests.factories import (
    MONDAY,
    NEXT_MONDAY,
    NOW,
    Shop,
    add_appointment,
    add_shop,
    add_user,
    at,
)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clock, "utc_now", lambda: NOW)


@pytest.fixture
def shop(session: Session) -> Shop:
    return add_shop(session)


def get_slots(client: TestClient, shop: Shop, day: date = NEXT_MONDAY) -> list[str]:
    """Boş saatlerin başlangıçlarını HH:MM olarak döndürür."""
    response = client.get(
        f"/api/v1/barbers/{shop.barber_id}/availability",
        params={"date": day.isoformat(), "service_id": shop.service_id},
    )
    assert response.status_code == 200
    return [slot["starts_at"][11:16] for slot in response.json()["slots"]]


def test_slots_follow_working_hours_and_break(
    client: TestClient, shop: Shop
) -> None:
    slots = get_slots(client, shop)
    assert slots[:2] == ["09:00", "09:15"]
    # 30 dakikalık hizmet molaya ve kapanışa taşamaz.
    assert "12:30" in slots and "12:45" not in slots
    assert "13:30" not in slots and "14:00" in slots
    assert slots[-1] == "18:30"
    assert len(slots) == 15 + 19


def test_response_uses_istanbul_offset(client: TestClient, shop: Shop) -> None:
    response = client.get(
        f"/api/v1/barbers/{shop.barber_id}/availability",
        params={"date": "2030-01-14", "service_id": shop.service_id},
    )
    assert response.json()["date"] == "2030-01-14"
    assert response.json()["slots"][0] == {
        "starts_at": "2030-01-14T09:00:00+03:00",
        "ends_at": "2030-01-14T09:30:00+03:00",
    }


def test_slots_depend_on_service_duration(
    client: TestClient, session: Session, shop: Shop
) -> None:
    service = session.get(Service, shop.service_id)
    assert service is not None
    service.duration_minutes = 45
    session.commit()
    slots = get_slots(client, shop)
    assert "12:15" in slots and "12:30" not in slots
    assert slots[-1] == "18:15"


def test_confirmed_appointment_blocks_only_overlapping_slots(
    client: TestClient, session: Session, shop: Shop
) -> None:
    customer_id = add_user(session)
    add_appointment(session, shop, customer_id, at(10))
    add_appointment(session, shop, customer_id, at(15), AppointmentStatus.CANCELLED)
    slots = get_slots(client, shop)
    assert {"09:30", "10:30", "15:00"} <= set(slots)
    assert not {"09:45", "10:00", "10:15"} & set(slots)


def test_past_slots_are_hidden_today(
    client: TestClient, shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(clock, "utc_now", lambda: at(10, day=MONDAY))
    # Tam şu anda başlayan saat de geçmiş sayılır.
    assert get_slots(client, shop, MONDAY)[0] == "10:15"


def test_day_off_and_time_off_have_no_slots(
    client: TestClient, session: Session, shop: Shop
) -> None:
    assert get_slots(client, shop, NEXT_MONDAY + timedelta(days=1)) == []
    session.add(
        TimeOff(
            barber_id=shop.barber_id,
            start_date=NEXT_MONDAY - timedelta(days=2),
            end_date=NEXT_MONDAY,
        )
    )
    session.commit()
    assert get_slots(client, shop) == []
    assert get_slots(client, shop, NEXT_MONDAY + timedelta(days=7)) != []


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        ("2030-01-06", 422),
        ("2030-01-07", 200),
        ("2030-02-06", 200),
        ("2030-02-07", 422),
        ("9999-12-31", 422),
        ("gecersiz", 422),
    ],
)
def test_date_limits(
    client: TestClient, shop: Shop, day: str, expected: int
) -> None:
    response = client.get(
        f"/api/v1/barbers/{shop.barber_id}/availability",
        params={"date": day, "service_id": shop.service_id},
    )
    assert response.status_code == expected


def test_today_is_calculated_in_istanbul(
    client: TestClient, shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    # UTC'de 6 Ocak 22:00, İstanbul'da 7 Ocak 01:00
    monkeypatch.setattr(clock, "utc_now", lambda: at(1, day=MONDAY))
    assert get_slots(client, shop, MONDAY)[0] == "09:00"


def test_unknown_or_inactive_records_return_404(
    client: TestClient, session: Session, shop: Shop
) -> None:
    def status(barber_id: int, service_id: int) -> int:
        return client.get(
            f"/api/v1/barbers/{barber_id}/availability",
            params={"date": "2030-01-14", "service_id": service_id},
        ).status_code

    assert status(2_147_483_647, shop.service_id) == 404
    assert status(shop.barber_id, 2_147_483_647) == 404

    service = session.get(Service, shop.service_id)
    assert service is not None
    service.is_active = False
    session.commit()
    assert status(shop.barber_id, shop.service_id) == 404

    service.is_active = True
    barber = session.get(Barber, shop.barber_id)
    assert barber is not None
    barber.is_active = False
    session.commit()
    assert status(shop.barber_id, shop.service_id) == 404


def test_slot_must_fit_one_interval(
    client: TestClient, session: Session, shop: Shop
) -> None:
    session.add(
        WorkingHour(
            barber_id=shop.barber_id,
            weekday=0,
            start_time=time(13),
            end_time=time(14),
        )
    )
    session.commit()
    slots = get_slots(client, shop)
    assert "13:00" in slots and "13:30" in slots
    assert "12:45" not in slots and "13:45" not in slots
