from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from psycopg.errors import ExclusionViolation
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core import clock
from app.models import (
    Appointment,
    AppointmentStatus,
    Barber,
    Service,
    TimeOff,
    UserRole,
)
from app.models.appointment import BARBER_OVERLAP_CONSTRAINT
from app.services import availability
from tests.conftest import Headers, auth_headers
from tests.factories import (
    MONDAY,
    NEXT_MONDAY,
    NOW,
    Shop,
    add_appointment,
    add_shop,
    add_user,
    at,
    booking_body,
    build_appointment,
    record_id,
)

URL = "/api/v1/appointments"


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clock, "utc_now", lambda: NOW)


@pytest.fixture
def shop(session: Session) -> Shop:
    return add_shop(session)


@pytest.fixture
def customer_id(session: Session) -> int:
    return add_user(session)


@pytest.fixture
def headers(customer_id: int) -> Headers:
    return auth_headers(customer_id)


def book(
    client: TestClient, shop: Shop, headers: Headers, starts_at: datetime
) -> int:
    response = client.post(URL, json=booking_body(shop, starts_at), headers=headers)
    return response.status_code


# Oluşturma


def test_create_sets_end_and_price_and_keeps_them(
    client: TestClient,
    session: Session,
    shop: Shop,
    customer_id: int,
    headers: Headers,
) -> None:
    response = client.post(URL, json=booking_body(shop, at(10)), headers=headers)
    assert response.status_code == 201
    created = response.json()
    assert created["customer_id"] == customer_id
    assert created["starts_at"] == "2030-01-14T10:00:00+03:00"
    assert created["ends_at"] == "2030-01-14T10:30:00+03:00"
    assert (created["price"], created["status"]) == ("100.00", "confirmed")

    # Hizmet sonradan değişse de mevcut randevu aynı kalır.
    service = session.get(Service, shop.service_id)
    assert service is not None
    service.price, service.duration_minutes = Decimal("999.00"), 60
    session.commit()
    response = client.get(f"{URL}/{created['id']}", headers=headers)
    assert response.json() == created


def test_creation_requires_customer(
    client: TestClient, shop: Shop, admin_headers: Headers
) -> None:
    body = booking_body(shop, at(10))
    assert client.post(URL, json=body).status_code == 401
    assert client.post(URL, json=body, headers=admin_headers).status_code == 403


def test_overlap_is_rejected_and_adjacent_is_accepted(
    client: TestClient, session: Session, shop: Shop, headers: Headers
) -> None:
    assert book(client, shop, headers, at(10)) == 201
    other_headers = auth_headers(add_user(session))
    for minute in (0, 15):
        assert book(client, shop, other_headers, at(10, minute)) == 409
    assert book(client, shop, other_headers, at(9, 45)) == 409
    assert book(client, shop, other_headers, at(9, 30)) == 201
    assert book(client, shop, other_headers, at(10, 30)) == 201


@pytest.mark.parametrize("skip_service_check", [False, True])
def test_partial_overlap_with_45_minute_appointment_is_rejected(
    client: TestClient,
    session: Session,
    shop: Shop,
    headers: Headers,
    monkeypatch: pytest.MonkeyPatch,
    skip_service_check: bool,
) -> None:
    """10:00-10:45 doluyken 10:30 reddedilir, 10:45 kabul edilir."""
    long_service = Service(
        name="45 dakikalık hizmet", duration_minutes=45, price=Decimal("150.00")
    )
    session.add(long_service)
    session.flush()
    long_shop = Shop(shop.barber_id, record_id(long_service))
    session.commit()
    if skip_service_check:
        # Çakışmayı yalnızca veritabanı constraint'i engeller.
        monkeypatch.setattr(availability, "find_slot_problem", lambda *_: None)

    response = client.post(URL, json=booking_body(long_shop, at(10)), headers=headers)
    assert response.status_code == 201
    assert response.json()["ends_at"] == "2030-01-14T10:45:00+03:00"

    other_headers = auth_headers(add_user(session))
    response = client.post(
        URL, json=booking_body(shop, at(10, 30)), headers=other_headers
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Seçilen saat dolu"
    assert book(client, shop, other_headers, at(10, 45)) == 201


def test_customer_can_book_two_barbers_at_same_time(
    client: TestClient, session: Session, shop: Shop, headers: Headers
) -> None:
    assert book(client, shop, headers, at(10)) == 201
    assert book(client, add_shop(session), headers, at(10)) == 201


@pytest.mark.parametrize(
    "starts_at",
    [
        "2030-01-14T10:00:00",  # UTC farkı yok
        "2030-01-14T10:10:00+03:00",
        "2030-01-14T10:00:01+03:00",
        "2030-01-14T10:00:00+03:10",  # İstanbul saatiyle 09:50
        "2030-01-07T08:45:00+03:00",
        "2030-01-07T09:00:00+03:00",  # tam şu an
        "2030-02-07T10:00:00+03:00",  # 31 gün sonra
        "0001-01-01T00:00:00+14:00",
        "9999-12-31T23:45:00-12:00",
        "gecersiz",
    ],
)
def test_invalid_start_is_rejected(
    client: TestClient, shop: Shop, headers: Headers, starts_at: str
) -> None:
    body = booking_body(shop, at(10)) | {"starts_at": starts_at}
    assert client.post(URL, json=body, headers=headers).status_code == 422


def test_equivalent_utc_offset_is_accepted(
    client: TestClient, shop: Shop, headers: Headers
) -> None:
    body = booking_body(shop, at(10)) | {"starts_at": "2030-01-14T07:00:00Z"}
    response = client.post(URL, json=body, headers=headers)
    assert response.status_code == 201
    assert response.json()["starts_at"] == "2030-01-14T10:00:00+03:00"


def test_client_cannot_set_server_fields(
    client: TestClient, shop: Shop, headers: Headers
) -> None:
    extras: list[dict[str, str | int]] = [
        {"price": "1.00"},
        {"ends_at": "2030-01-14T10:15:00+03:00"},
        {"customer_id": 1},
    ]
    for extra in extras:
        body = booking_body(shop, at(10)) | extra
        assert client.post(URL, json=body, headers=headers).status_code == 422


@pytest.mark.parametrize(
    "starts_at",
    [
        at(8, 45),
        at(12, 45),  # molaya taşar
        at(13),
        at(18, 45),  # kapanışa taşar
        at(10, day=NEXT_MONDAY + timedelta(days=1)),  # çalışılmayan gün
    ],
)
def test_outside_working_hours_is_rejected(
    client: TestClient, shop: Shop, headers: Headers, starts_at: datetime
) -> None:
    assert book(client, shop, headers, starts_at) == 409


def test_time_off_is_rejected(
    client: TestClient, session: Session, shop: Shop, headers: Headers
) -> None:
    session.add(
        TimeOff(
            barber_id=shop.barber_id, start_date=NEXT_MONDAY, end_date=NEXT_MONDAY
        )
    )
    session.commit()
    assert book(client, shop, headers, at(10)) == 409


def test_unknown_and_inactive_records_are_rejected(
    client: TestClient, session: Session, shop: Shop, headers: Headers
) -> None:
    unknown = 2_147_483_647
    assert book(client, Shop(unknown, shop.service_id), headers, at(10)) == 404
    assert book(client, Shop(shop.barber_id, unknown), headers, at(10)) == 404

    service = session.get(Service, shop.service_id)
    assert service is not None
    service.is_active = False
    session.commit()
    assert book(client, shop, headers, at(10)) == 409

    service.is_active = True
    barber = session.get(Barber, shop.barber_id)
    assert barber is not None
    barber.is_active = False
    session.commit()
    assert book(client, shop, headers, at(10)) == 409


def test_every_listed_slot_can_be_booked(
    client: TestClient, shop: Shop, headers: Headers
) -> None:
    path = f"/api/v1/barbers/{shop.barber_id}/availability"
    params: dict[str, str | int] = {
        "date": "2030-01-14",
        "service_id": shop.service_id,
    }
    slots = client.get(path, params=params).json()["slots"]
    # İlk ve son saatler, çalışma aralıklarının sınırlarını da dener.
    for slot in (slots[0], slots[14], slots[15], slots[-1]):
        body = booking_body(shop, at(10)) | {"starts_at": slot["starts_at"]}
        assert client.post(URL, json=body, headers=headers).status_code == 201
        remaining = client.get(path, params=params).json()["slots"]
        assert slot not in remaining


# Veritabanı constraint'i


def test_constraint_rejects_overlap_when_service_check_is_skipped(
    client: TestClient,
    shop: Shop,
    headers: Headers,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(availability, "find_slot_problem", lambda *_: None)
    assert book(client, shop, headers, at(10)) == 201
    response = client.post(URL, json=booking_body(shop, at(10, 15)), headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"] == "Seçilen saat dolu"
    assert len(client.get(URL, headers=headers).json()) == 1


def test_constraint_rules_in_database(
    session: Session, shop: Shop, customer_id: int
) -> None:
    add_appointment(session, shop, customer_id, at(10))
    add_appointment(session, shop, customer_id, at(10, 30))
    add_appointment(session, shop, customer_id, at(10), AppointmentStatus.CANCELLED)
    add_appointment(session, add_shop(session), customer_id, at(10))

    session.add(build_appointment(shop, customer_id, at(10, 15)))
    with pytest.raises(IntegrityError) as error:
        session.flush()
    session.rollback()
    assert isinstance(error.value.orig, ExclusionViolation)
    assert error.value.orig.diag.constraint_name == BARBER_OVERLAP_CONSTRAINT


# Listeleme ve ayrıntı


def test_customer_sees_only_own_appointments(
    client: TestClient,
    session: Session,
    shop: Shop,
    customer_id: int,
    headers: Headers,
    admin_headers: Headers,
) -> None:
    own = add_appointment(session, shop, customer_id, at(11))
    other_customer = add_user(session)
    other = add_appointment(session, shop, other_customer, at(10))

    assert client.get(URL).status_code == 401
    assert [item["id"] for item in client.get(URL, headers=headers).json()] == [own]
    listed = client.get(URL, headers=admin_headers).json()
    assert [item["id"] for item in listed] == [other, own]

    assert client.get(f"{URL}/{own}").status_code == 401
    assert client.get(f"{URL}/{own}", headers=headers).status_code == 200
    assert client.get(f"{URL}/{other}", headers=headers).status_code == 404
    assert client.get(f"{URL}/{other}", headers=admin_headers).status_code == 200


def test_list_filters_and_pagination(
    client: TestClient,
    session: Session,
    shop: Shop,
    customer_id: int,
    headers: Headers,
) -> None:
    # İstanbul gününün ilk ve son randevuları, UTC'de farklı günlere denk gelir.
    first = add_appointment(session, shop, customer_id, at(0))
    last = add_appointment(
        session, shop, customer_id, at(23, 30), AppointmentStatus.CANCELLED
    )
    next_day = add_appointment(
        session, shop, customer_id, at(0, day=NEXT_MONDAY + timedelta(days=1))
    )

    def ids(**params: str | int) -> list[int]:
        response = client.get(URL, params=params, headers=headers)
        assert response.status_code == 200
        return [item["id"] for item in response.json()]

    assert ids() == [first, last, next_day]
    assert ids(date_from="2030-01-14", date_to="2030-01-14") == [first, last]
    assert ids(date_from="2030-01-15") == [next_day]
    assert ids(status="cancelled") == [last]
    assert ids(limit=1, offset=1) == [last]


def test_admin_filters_by_barber_and_customer(
    client: TestClient,
    session: Session,
    shop: Shop,
    customer_id: int,
    headers: Headers,
    admin_headers: Headers,
) -> None:
    other_shop, other_customer = add_shop(session), add_user(session)
    first = add_appointment(session, shop, customer_id, at(10))
    second = add_appointment(session, other_shop, other_customer, at(10))

    for params, expected in (
        ({"barber_id": shop.barber_id}, first),
        ({"customer_id": other_customer}, second),
    ):
        response = client.get(URL, params=params, headers=admin_headers)
        assert [item["id"] for item in response.json()] == [expected]
        # Müşteri bu filtreleri kendi bilgileriyle bile kullanamaz.
        response = client.get(URL, params=params, headers=headers)
        assert response.status_code == 403


@pytest.mark.parametrize(
    "params",
    [
        {"limit": "0"},
        {"limit": "101"},
        {"offset": "-1"},
        {"status": "booked"},
        {"date_from": "2030-01-15", "date_to": "2030-01-14"},
        {"date_to": "9999-12-31"},
    ],
)
def test_invalid_filters_are_rejected(
    client: TestClient, headers: Headers, params: dict[str, str]
) -> None:
    assert client.get(URL, params=params, headers=headers).status_code == 422


# İptal


def test_cancel_reopens_slot(
    client: TestClient,
    session: Session,
    shop: Shop,
    customer_id: int,
    headers: Headers,
) -> None:
    appointment_id = add_appointment(session, shop, customer_id, at(10))
    path = f"{URL}/{appointment_id}/cancel"
    assert client.post(path).status_code == 401

    response = client.post(path, headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["cancelled_at"] == "2030-01-07T09:00:00+03:00"

    assert client.post(path, headers=headers).status_code == 409
    assert book(client, shop, headers, at(10)) == 201
    assert session.get(Appointment, appointment_id) is not None


@pytest.mark.parametrize(
    ("role", "minutes_left", "expected"),
    [
        (UserRole.CUSTOMER, 120, 200),
        (UserRole.CUSTOMER, 119, 409),
        (UserRole.CUSTOMER, 0, 409),
        (UserRole.ADMIN, 1, 200),
        (UserRole.ADMIN, 0, 409),
        (UserRole.ADMIN, -60, 409),
    ],
)
def test_cancellation_time_limits(
    client: TestClient,
    session: Session,
    shop: Shop,
    customer_id: int,
    monkeypatch: pytest.MonkeyPatch,
    role: UserRole,
    minutes_left: int,
    expected: int,
) -> None:
    starts_at = at(15, day=MONDAY)
    appointment_id = add_appointment(session, shop, customer_id, starts_at)
    user_id = customer_id if role == UserRole.CUSTOMER else add_user(session, role)
    now = starts_at - timedelta(minutes=minutes_left)
    monkeypatch.setattr(clock, "utc_now", lambda: now)

    response = client.post(
        f"{URL}/{appointment_id}/cancel", headers=auth_headers(user_id)
    )
    assert response.status_code == expected


def test_other_customer_cannot_cancel(
    client: TestClient, session: Session, shop: Shop, customer_id: int
) -> None:
    appointment_id = add_appointment(session, shop, customer_id, at(10))
    response = client.post(
        f"{URL}/{appointment_id}/cancel", headers=auth_headers(add_user(session))
    )
    assert response.status_code == 404
    appointment = session.get(Appointment, appointment_id)
    assert appointment is not None
    assert appointment.status == AppointmentStatus.CONFIRMED
