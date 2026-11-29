"""Bütün hataların ortak biçimi: detail ve yalnızca alan hatalarında errors."""

import logging

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError as PsycopgOperationalError
from sqlalchemy.exc import OperationalError

from app.main import app
from app.services import catalog
from tests.conftest import Headers

type Json = dict[str, str | int | list[dict[str, str | int]]]


def field_errors(
    client: TestClient, path: str, body: Json, headers: Headers
) -> dict[str, str]:
    response = client.post(f"/api/v1{path}", json=body, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert set(content) == {"detail", "errors"}
    assert content["detail"] == "Gönderilen bilgiler geçersiz"
    return {error["field"]: error["message"] for error in content["errors"]}


def test_registration_errors_are_turkish(client: TestClient) -> None:
    body: Json = {
        "email": "gecersiz",
        "phone": "abc",
        "password": "kisa123",
        "role": "admin",
    }
    assert field_errors(client, "/auth/register", body, {}) == {
        "email": "Geçerli bir e-posta adresi olmalı",
        "full_name": "Bu alan zorunlu",
        "phone": "Biçimi geçersiz",
        "password": "Uzunluğu en az 8 olmalı",
        "role": "Bu alan gönderilemez",
    }


def test_number_errors_are_turkish(
    client: TestClient, admin_headers: Headers
) -> None:
    body: Json = {"name": "x" * 101, "duration_minutes": 4, "price": "10.999"}
    assert field_errors(client, "/services", body, admin_headers) == {
        "name": "En fazla 100 karakter olmalı",
        "duration_minutes": "En az 5 olmalı",
        "price": "En fazla 2 ondalık basamak içerebilir",
    }


def test_appointment_errors_are_turkish(
    client: TestClient, customer_headers: Headers
) -> None:
    body: Json = {
        "barber_id": "abc",
        "service_id": 0,
        "starts_at": "2030-01-14T10:00:00",
    }
    assert field_errors(client, "/appointments", body, customer_headers) == {
        "barber_id": "Tam sayı olmalı",
        "service_id": "En az 1 olmalı",
        "starts_at": "UTC farkı içermeli (ör. +03:00)",
    }


def test_custom_and_nested_errors(
    client: TestClient, admin_headers: Headers
) -> None:
    intervals = [{"weekday": 0, "start_time": "09:10", "end_time": "10:00"}]
    response = client.put(
        "/api/v1/barbers/1/working-hours",
        json={"intervals": intervals},
        headers=admin_headers,
    )
    assert response.status_code == 422
    assert response.json()["errors"] == [
        {
            "field": "intervals.0.start_time",
            "message": "Saat 15 dakikanın katı olmalı",
        }
    ]


def test_query_and_json_errors(
    client: TestClient, customer_headers: Headers
) -> None:
    response = client.get(
        "/api/v1/appointments",
        params={"date_from": "2030-01-15", "date_to": "2030-01-14"},
        headers=customer_headers,
    )
    assert response.status_code == 422
    assert response.json()["errors"] == [
        {
            "field": "query",
            "message": "date_from, date_to değerinden sonra olamaz",
        }
    ]

    response = client.post(
        "/api/v1/auth/register",
        content="{",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["errors"] == [
        {"field": "body", "message": "Geçerli bir JSON değil"}
    ]


def test_framework_errors_use_common_format(client: TestClient) -> None:
    response = client.get("/olmayan-adres")
    assert response.status_code == 404
    assert response.json() == {"detail": "Adres bulunamadı"}

    response = client.put("/api/v1/auth/login")
    assert response.status_code == 405
    assert response.json() == {
        "detail": "Bu adres bu HTTP metodunu desteklemiyor"
    }
    assert response.headers["Allow"] == "POST"


def test_app_errors_use_common_format(client: TestClient) -> None:
    response = client.get("/api/v1/barbers/2147483647")
    assert response.status_code == 404
    assert response.json() == {"detail": "Berber bulunamadı"}


def test_database_error_returns_503_without_details(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail(*_: object) -> None:
        raise OperationalError("SELECT", {}, PsycopgOperationalError("gizli-sunucu"))

    monkeypatch.setattr(catalog, "list_services", fail)
    with caplog.at_level(logging.ERROR):
        response = client.get("/api/v1/services")
    assert response.status_code == 503
    assert response.json() == {
        "detail": "Veritabanına şu anda ulaşılamıyor, lütfen tekrar deneyin"
    }
    assert "OperationalError" in caplog.text
    assert "gizli-sunucu" not in caplog.text


def test_unexpected_error_returns_json_without_details(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError("gizli ayrıntı")

    monkeypatch.setattr(catalog, "list_services", fail)
    # `client` fixture'ı oturumu test veritabanına yönlendirir.
    response = TestClient(app, raise_server_exceptions=False).get("/api/v1/services")
    assert response.status_code == 500
    assert response.json() == {"detail": "Beklenmeyen bir hata oluştu"}


def test_openapi_documents_common_error_format() -> None:
    schema = app.openapi()
    assert "HTTPValidationError" not in schema["components"]["schemas"]
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            for code, response in operation["responses"].items():
                if int(code) >= 400:
                    reference = response["content"]["application/json"]["schema"]
                    assert reference == {
                        "$ref": "#/components/schemas/ErrorResponse"
                    }, f"{method} {path} {code}"
