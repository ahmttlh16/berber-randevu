from collections.abc import Iterator

from fastapi import APIRouter
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.api.routers import barbers, services
from tests.conftest import Headers

ADMIN_ENDPOINTS = {
    ("POST", "/barbers"),
    ("PATCH", "/barbers/{barber_id}"),
    ("DELETE", "/barbers/{barber_id}"),
    ("PUT", "/barbers/{barber_id}/working-hours"),
    ("GET", "/barbers/{barber_id}/time-off"),
    ("POST", "/barbers/{barber_id}/time-off"),
    ("DELETE", "/barbers/{barber_id}/time-off/{time_off_id}"),
    ("POST", "/services"),
    ("PATCH", "/services/{service_id}"),
    ("DELETE", "/services/{service_id}"),
}


def endpoints(*routers: APIRouter) -> Iterator[tuple[str, str]]:
    for router in routers:
        for route in router.routes:
            assert isinstance(route, APIRoute)
            for method in route.methods:
                yield method, route.path


def test_management_endpoints_are_only_on_admin_routers() -> None:
    admin = set(endpoints(barbers.admin_router, services.admin_router))
    public = set(endpoints(barbers.public_router, services.public_router))
    assert admin == ADMIN_ENDPOINTS
    assert {method for method, _ in public} == {"GET"}


def test_admin_endpoints_require_admin(
    client: TestClient, customer_headers: Headers
) -> None:
    for method, template in sorted(ADMIN_ENDPOINTS):
        path = "/api/v1" + template
        for name in ("barber_id", "service_id", "time_off_id"):
            path = path.replace("{" + name + "}", "1")
        label = f"{method} {path}"
        assert client.request(method, path).status_code == 401, label
        assert (
            client.request(method, path, headers=customer_headers).status_code == 403
        ), label


def test_only_admin_can_list_inactive_records(
    client: TestClient, customer_headers: Headers, admin_headers: Headers
) -> None:
    for path in ("/api/v1/barbers", "/api/v1/services"):
        params = {"include_inactive": "true"}
        assert client.get(path, params=params).status_code == 401
        assert (
            client.get(path, params=params, headers=customer_headers).status_code
            == 403
        )
        assert (
            client.get(path, params=params, headers=admin_headers).status_code == 200
        )


def test_public_list_ignores_invalid_token(client: TestClient) -> None:
    headers = {"Authorization": "Bearer gecersiz"}
    for path in ("/api/v1/barbers", "/api/v1/services"):
        assert client.get(path, headers=headers).status_code == 200
