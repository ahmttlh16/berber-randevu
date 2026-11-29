import pytest
from fastapi.testclient import TestClient

from tests.conftest import Headers

type ServiceBody = dict[str, str | int]


def service_body(**changes: str | int) -> ServiceBody:
    body: ServiceBody = {
        "name": "Test hizmeti",
        "duration_minutes": 30,
        "price": "250.50",
    }
    return body | changes


@pytest.fixture
def service_id(client: TestClient, admin_headers: Headers) -> int:
    response = client.post(
        "/api/v1/services", json=service_body(), headers=admin_headers
    )
    assert response.status_code == 201
    return int(response.json()["id"])


def test_public_list_and_detail(client: TestClient, service_id: int) -> None:
    expected = service_body() | {"id": service_id, "is_active": True}
    assert expected in client.get("/api/v1/services").json()
    response = client.get(f"/api/v1/services/{service_id}")
    assert response.status_code == 200
    assert response.json() == expected


def test_update_changes_only_sent_fields(
    client: TestClient, admin_headers: Headers, service_id: int
) -> None:
    response = client.patch(
        f"/api/v1/services/{service_id}",
        json={"price": "300.00", "name": None},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["price"] == "300.00"
    assert response.json()["name"] == "Test hizmeti"


def test_duplicate_name_is_rejected(
    client: TestClient, admin_headers: Headers, service_id: int
) -> None:
    response = client.post(
        "/api/v1/services", json=service_body(), headers=admin_headers
    )
    assert response.status_code == 409

    other = client.post(
        "/api/v1/services", json=service_body(name="Başka"), headers=admin_headers
    ).json()
    response = client.patch(
        f"/api/v1/services/{other['id']}",
        json={"name": "Test hizmeti"},
        headers=admin_headers,
    )
    assert response.status_code == 409


def test_deactivate_and_reactivate(
    client: TestClient, admin_headers: Headers, service_id: int
) -> None:
    path = f"/api/v1/services/{service_id}"
    assert client.delete(path, headers=admin_headers).status_code == 204
    assert client.get(path).status_code == 404
    public = client.get("/api/v1/services").json()
    assert service_id not in [service["id"] for service in public]
    everything = client.get(
        "/api/v1/services", params={"include_inactive": True}, headers=admin_headers
    ).json()
    assert service_id in [service["id"] for service in everything]

    response = client.patch(path, json={"is_active": True}, headers=admin_headers)
    assert response.status_code == 200
    assert client.get(path).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"duration_minutes": 4},
        {"duration_minutes": 481},
        {"price": "-1"},
        {"price": "10.999"},
        {"price": "123456789.00"},
        {"name": ""},
    ],
)
def test_invalid_service_is_rejected(
    client: TestClient, admin_headers: Headers, changes: dict[str, str | int]
) -> None:
    response = client.post(
        "/api/v1/services", json=service_body(**changes), headers=admin_headers
    )
    assert response.status_code == 422


def test_management_of_unknown_service_returns_404(
    client: TestClient, admin_headers: Headers
) -> None:
    path = "/api/v1/services/2147483647"
    assert client.get(path).status_code == 404
    assert client.patch(path, json={}, headers=admin_headers).status_code == 404
    assert client.delete(path, headers=admin_headers).status_code == 404
