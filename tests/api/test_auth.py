from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models import User, UserRole
from tests.conftest import Headers, UserFactory, auth_headers

PASSWORD = "guclu-sifre-123"


def registration(**changes: str) -> dict[str, str]:
    return {
        "email": "musteri@example.com",
        "full_name": "Ayşe Kaya",
        "phone": "+90 555 000 00 00",
        "password": PASSWORD,
    } | changes


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_register_login_and_me(client: TestClient, session: Session) -> None:
    response = client.post(
        "/api/v1/auth/register", json=registration(email="Musteri@Example.com")
    )
    assert response.status_code == 201
    assert response.json()["email"] == "musteri@example.com"
    assert response.json()["role"] == "customer"
    assert response.json()["created_at"].endswith("+03:00")
    assert "password" not in response.text

    stored = session.exec(
        select(User.hashed_password).where(User.email == "musteri@example.com")
    ).one()
    session.commit()
    assert stored.startswith("$argon2")
    assert PASSWORD not in stored

    response = client.post(
        "/api/v1/auth/login",
        data={"username": "MUSTERI@example.com", "password": PASSWORD},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"

    token = response.json()["access_token"]
    response = client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "musteri@example.com"
    assert "hashed_password" not in response.json()


def test_duplicate_email_is_rejected(client: TestClient) -> None:
    assert (
        client.post("/api/v1/auth/register", json=registration()).status_code == 201
    )
    response = client.post(
        "/api/v1/auth/register", json=registration(email="MUSTERI@example.com")
    )
    assert response.status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"role": "admin"},
        {"email": "gecersiz"},
        {"password": "kisa123"},
        {"password": "x" * 129},
        {"full_name": "   "},
        {"full_name": "Ay\x00şe"},
        {"phone": "abc"},
    ],
)
def test_invalid_registration_is_rejected(
    client: TestClient, changes: dict[str, str]
) -> None:
    body = registration(**changes)
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 422
    # Hata yanıtı gönderilen şifreyi geri döndürmez.
    assert body["password"] not in response.text


def test_login_errors_do_not_reveal_registered_email(
    client: TestClient, session: Session
) -> None:
    client.post("/api/v1/auth/register", json=registration())
    wrong_password = {"username": "musteri@example.com", "password": "yanlis-sifre"}
    attempts = [
        wrong_password,
        {"username": "yok@example.com", "password": PASSWORD},
        {"username": "a\x00b", "password": PASSWORD},
    ]
    responses = [client.post("/api/v1/auth/login", data=data) for data in attempts]

    user = session.exec(select(User).where(User.email == "musteri@example.com")).one()
    user.is_active = False
    session.commit()
    responses.append(
        client.post(
            "/api/v1/auth/login",
            data={"username": "musteri@example.com", "password": PASSWORD},
        )
    )

    assert {response.status_code for response in responses} == {401}
    assert len({response.text for response in responses}) == 1


def test_missing_token_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_invalid_tokens_are_rejected(
    client: TestClient, make_user: UserFactory, session: Session
) -> None:
    user_id = make_user().id
    assert user_id is not None
    session.commit()
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=1)}
    secret = get_settings().jwt_secret_key.get_secret_value()
    rejected_tokens = {
        "bozuk": "gecersiz",
        "suresi dolmus": create_access_token(user_id, timedelta(minutes=-1)),
        "yanlis anahtar": jwt.encode(claims, "y" * 40, algorithm="HS256"),
        "imzasiz": jwt.encode(claims, None, algorithm="none"),
        "suresiz": jwt.encode(
            {"sub": str(user_id), "iat": now}, secret, algorithm="HS256"
        ),
        "sayi olmayan kullanici": jwt.encode(
            claims | {"sub": "abc"}, secret, algorithm="HS256"
        ),
        "olmayan kullanici": create_access_token(2_147_483_647),
    }
    statuses = {
        name: client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}
        ).status_code
        for name, token in rejected_tokens.items()
    }
    assert statuses == dict.fromkeys(rejected_tokens, 401)


def test_inactive_user_token_is_rejected(
    client: TestClient, make_user: UserFactory, session: Session
) -> None:
    headers = auth_headers(make_user(is_active=False).id)
    session.commit()
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401


def test_role_is_read_from_database_on_every_request(
    client: TestClient, make_user: UserFactory, session: Session
) -> None:
    user = make_user(role=UserRole.ADMIN)
    headers: Headers = auth_headers(user.id)
    session.commit()
    body = {"full_name": "Yeni Berber"}
    assert (
        client.post("/api/v1/barbers", json=body, headers=headers).status_code == 201
    )

    user.role = UserRole.CUSTOMER
    session.commit()
    assert (
        client.post("/api/v1/barbers", json=body, headers=headers).status_code == 403
    )
