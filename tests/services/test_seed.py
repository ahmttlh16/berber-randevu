import pytest
from sqlmodel import Session, col, select

from app.core.config import Settings
from app.core.exceptions import ConflictError
from app.core.security import verify_password
from app.models import Barber, Service, User, UserRole
from app.schemas.user import UserCreate
from app.scripts import seed as seed_script
from app.services.seed import BARBERS, seed_database
from tests.conftest import UserFactory

PASSWORD = "admin-test-sifresi"


def admin_data(email: str = "yonetici@example.com") -> UserCreate:
    return UserCreate.model_validate(
        {
            "email": email,
            "full_name": "Yönetici",
            "phone": "0000000000",
            "password": PASSWORD,
        }
    )


def test_seed_adds_expected_records_once(session: Session) -> None:
    assert len(seed_database(session, admin_data())) == 6

    admin = session.exec(
        select(User).where(User.email == "yonetici@example.com")
    ).one()
    assert admin.role == UserRole.ADMIN
    assert verify_password(PASSWORD, admin.hashed_password)

    names = [barber.full_name for barber in BARBERS]
    barbers = session.exec(
        select(Barber).where(col(Barber.full_name).in_(names))
    ).all()
    assert [len(barber.working_hours) for barber in barbers] == [12, 12]

    services = session.exec(select(Service)).all()
    assert {item.name: item.duration_minutes for item in services} == {
        "Saç kesimi": 30,
        "Sakal": 15,
        "Saç + sakal": 45,
    }

    assert seed_database(session, admin_data()) == []


def test_seed_does_not_promote_existing_customer(
    session: Session, make_user: UserFactory
) -> None:
    customer = make_user()
    with pytest.raises(ConflictError):
        seed_database(session, admin_data(customer.email))
    session.refresh(customer)
    assert customer.role == UserRole.CUSTOMER
    assert session.exec(select(Service)).all() == []


@pytest.mark.parametrize("password", [None, "kisa"])
def test_seed_script_stops_before_connecting_on_invalid_password(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    password: str | None,
) -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql://u:p@127.0.0.1:1/app",
        jwt_secret_key="x" * 40,
        admin_password=password,
    )

    def fail() -> None:
        pytest.fail("Veritabanına bağlanılmamalıydı")

    monkeypatch.setattr(seed_script, "get_settings", lambda: settings)
    monkeypatch.setattr(seed_script, "get_engine", fail)

    assert seed_script.main() == 1
    output = capsys.readouterr().out
    assert "ADMIN_PASSWORD" in output
    assert "kisa" not in output


def test_seed_script_hides_invalid_setting_values(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def invalid_settings() -> Settings:
        return Settings(
            _env_file=None,
            database_url="mysql://u:gizli@localhost/app",
            jwt_secret_key="gizli",
        )

    monkeypatch.setattr(seed_script, "get_settings", invalid_settings)
    assert seed_script.main() == 1
    output = capsys.readouterr().out
    assert "DATABASE_URL, JWT_SECRET_KEY" in output
    assert "gizli" not in output
