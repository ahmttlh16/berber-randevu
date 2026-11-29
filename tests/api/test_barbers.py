from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core import clock
from app.models import Appointment, AppointmentStatus, Service
from tests.conftest import Headers, UserFactory

NOW = datetime(2030, 1, 7, 9, 0, tzinfo=UTC)
type Interval = dict[str, int | str]


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clock, "utc_now", lambda: NOW)


@pytest.fixture
def barber_id(client: TestClient, admin_headers: Headers) -> int:
    response = client.post(
        "/api/v1/barbers", json={"full_name": " Can Usta "}, headers=admin_headers
    )
    assert response.status_code == 201
    assert response.json()["full_name"] == "Can Usta"
    return int(response.json()["id"])


def add_appointment(
    session: Session,
    make_user: UserFactory,
    barber_id: int,
    starts_at: datetime,
    status: AppointmentStatus = AppointmentStatus.CONFIRMED,
) -> None:
    customer = make_user()
    service = Service(name="Test", duration_minutes=30, price=Decimal("100.00"))
    session.add(service)
    session.flush()
    assert customer.id is not None and service.id is not None
    session.add(
        Appointment(
            customer_id=customer.id,
            barber_id=barber_id,
            service_id=service.id,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=30),
            price=service.price,
            status=status,
            cancelled_at=NOW if status == AppointmentStatus.CANCELLED else None,
        )
    )
    session.commit()


def interval(weekday: int, start: str, end: str) -> Interval:
    return {"weekday": weekday, "start_time": start, "end_time": end}


def test_public_list_and_detail(client: TestClient, barber_id: int) -> None:
    listed = client.get("/api/v1/barbers").json()
    assert barber_id in [barber["id"] for barber in listed]

    response = client.get(f"/api/v1/barbers/{barber_id}")
    assert response.status_code == 200
    assert response.json() == {
        "id": barber_id,
        "full_name": "Can Usta",
        "is_active": True,
        "working_hours": [],
    }


@pytest.mark.parametrize(
    ("path_id", "expected"), [("2147483647", 404), ("2147483648", 422), ("0", 422)]
)
def test_unknown_or_invalid_barber_id(
    client: TestClient, path_id: str, expected: int
) -> None:
    assert client.get(f"/api/v1/barbers/{path_id}").status_code == expected


def test_deactivate_and_reactivate(
    client: TestClient, admin_headers: Headers, barber_id: int
) -> None:
    path = f"/api/v1/barbers/{barber_id}"
    assert client.delete(path, headers=admin_headers).status_code == 204
    assert client.get(path).status_code == 404
    public = client.get("/api/v1/barbers").json()
    assert barber_id not in [barber["id"] for barber in public]
    everyone = client.get(
        "/api/v1/barbers", params={"include_inactive": True}, headers=admin_headers
    ).json()
    assert barber_id in [barber["id"] for barber in everyone]

    # Pasifleştirme PATCH ile yapılamaz, böylece randevu kontrolü atlanamaz.
    response = client.patch(path, json={"is_active": False}, headers=admin_headers)
    assert response.status_code == 422

    response = client.patch(
        path, json={"is_active": True, "full_name": "Cem Usta"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert client.get(path).json()["full_name"] == "Cem Usta"


@pytest.mark.parametrize(
    ("starts_at", "status", "expected"),
    [
        (NOW + timedelta(days=1), AppointmentStatus.CONFIRMED, 409),
        (NOW + timedelta(days=1), AppointmentStatus.CANCELLED, 204),
        (NOW - timedelta(days=1), AppointmentStatus.CONFIRMED, 204),
    ],
)
def test_deactivation_checks_future_confirmed_appointments(
    client: TestClient,
    session: Session,
    make_user: UserFactory,
    admin_headers: Headers,
    barber_id: int,
    starts_at: datetime,
    status: AppointmentStatus,
    expected: int,
) -> None:
    add_appointment(session, make_user, barber_id, starts_at, status)
    response = client.delete(f"/api/v1/barbers/{barber_id}", headers=admin_headers)
    assert response.status_code == expected


def test_working_hours_are_replaced(
    client: TestClient, admin_headers: Headers, barber_id: int
) -> None:
    path = f"/api/v1/barbers/{barber_id}/working-hours"
    first = [
        interval(1, "10:00", "12:00"),
        interval(0, "14:00", "19:00"),
        interval(0, "09:00", "13:00"),
    ]
    response = client.put(path, json={"intervals": first}, headers=admin_headers)
    assert response.status_code == 200
    saved = client.get(f"/api/v1/barbers/{barber_id}").json()["working_hours"]
    assert [(item["weekday"], item["start_time"]) for item in saved] == [
        (0, "09:00:00"),
        (0, "14:00:00"),
        (1, "10:00:00"),
    ]

    # Aynı başlangıç saati yeniden kullanılabilir, bitişik aralıklar çakışmaz.
    second = [interval(0, "09:00", "12:00"), interval(0, "12:00", "15:45")]
    response = client.put(path, json={"intervals": second}, headers=admin_headers)
    assert response.status_code == 200
    saved = client.get(f"/api/v1/barbers/{barber_id}").json()["working_hours"]
    assert [item["end_time"] for item in saved] == ["12:00:00", "15:45:00"]

    response = client.put(path, json={"intervals": []}, headers=admin_headers)
    assert response.json()["working_hours"] == []


@pytest.mark.parametrize(
    "intervals",
    [
        [interval(7, "09:00", "10:00")],
        [interval(0, "09:10", "10:00")],
        [interval(0, "09:00", "10:00:30")],
        [interval(0, "10:00", "09:00")],
        [interval(0, "09:00", "09:00")],
        [interval(0, "09:00Z", "10:00")],
        [interval(0, "09:00", "12:00"), interval(0, "11:45", "13:00")],
    ],
)
def test_invalid_working_hours_are_rejected(
    client: TestClient,
    admin_headers: Headers,
    barber_id: int,
    intervals: list[Interval],
) -> None:
    response = client.put(
        f"/api/v1/barbers/{barber_id}/working-hours",
        json={"intervals": intervals},
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_time_off_create_list_delete(
    client: TestClient, admin_headers: Headers, barber_id: int
) -> None:
    path = f"/api/v1/barbers/{barber_id}/time-off"
    body = {"start_date": "2030-02-01", "end_date": "2030-02-03", "reason": "Tatil"}
    response = client.post(path, json=body, headers=admin_headers)
    assert response.status_code == 201
    time_off = response.json()
    assert client.get(path, headers=admin_headers).json() == [time_off]

    other = client.post(
        "/api/v1/barbers", json={"full_name": "Diğer"}, headers=admin_headers
    ).json()
    wrong_path = f"/api/v1/barbers/{other['id']}/time-off/{time_off['id']}"
    assert client.delete(wrong_path, headers=admin_headers).status_code == 404

    own_path = f"{path}/{time_off['id']}"
    assert client.delete(own_path, headers=admin_headers).status_code == 204
    assert client.get(path, headers=admin_headers).json() == []


@pytest.mark.parametrize(
    ("start", "end"),
    [("2030-02-03", "2030-02-01"), ("9999-12-31", "9999-12-31")],
)
def test_invalid_time_off_dates_are_rejected(
    client: TestClient, admin_headers: Headers, barber_id: int, start: str, end: str
) -> None:
    response = client.post(
        f"/api/v1/barbers/{barber_id}/time-off",
        json={"start_date": start, "end_date": end},
        headers=admin_headers,
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("starts_at", "status", "expected"),
    [
        # 10 Ocak, İstanbul saatiyle 9 Ocak 21:00 UTC'de başlar.
        (datetime(2030, 1, 9, 21, 0, tzinfo=UTC), AppointmentStatus.CONFIRMED, 409),
        (datetime(2030, 1, 10, 20, 30, tzinfo=UTC), AppointmentStatus.CONFIRMED, 409),
        (datetime(2030, 1, 9, 20, 30, tzinfo=UTC), AppointmentStatus.CONFIRMED, 201),
        (datetime(2030, 1, 10, 21, 0, tzinfo=UTC), AppointmentStatus.CONFIRMED, 201),
        (datetime(2030, 1, 10, 9, 0, tzinfo=UTC), AppointmentStatus.CANCELLED, 201),
    ],
)
def test_time_off_checks_appointments_in_istanbul_days(
    client: TestClient,
    session: Session,
    make_user: UserFactory,
    admin_headers: Headers,
    barber_id: int,
    starts_at: datetime,
    status: AppointmentStatus,
    expected: int,
) -> None:
    add_appointment(session, make_user, barber_id, starts_at, status)
    response = client.post(
        f"/api/v1/barbers/{barber_id}/time-off",
        json={"start_date": "2030-01-10", "end_date": "2030-01-10"},
        headers=admin_headers,
    )
    assert response.status_code == expected


def test_management_of_unknown_barber_returns_404(
    client: TestClient, admin_headers: Headers
) -> None:
    path = "/api/v1/barbers/2147483647"
    dates = {"start_date": "2030-02-01", "end_date": "2030-02-01"}
    responses = [
        client.patch(path, json={}, headers=admin_headers),
        client.delete(path, headers=admin_headers),
        client.put(
            f"{path}/working-hours", json={"intervals": []}, headers=admin_headers
        ),
        client.get(f"{path}/time-off", headers=admin_headers),
        client.post(f"{path}/time-off", json=dates, headers=admin_headers),
    ]
    assert [response.status_code for response in responses] == [404] * 5
