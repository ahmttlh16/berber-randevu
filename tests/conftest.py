from collections.abc import Callable, Generator
from itertools import count

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, create_engine

import app.core.database
import app.main
import app.scripts.seed
from app.core.config import PROJECT_ROOT, get_settings
from app.core.database import get_session
from app.core.security import create_access_token
from app.models import User, UserRole
from tests.db_guard import (
    UnsafeTestDatabaseError,
    database_identity,
    get_safe_test_url,
)

type UserFactory = Callable[..., User]
type Headers = dict[str, str]


@pytest.fixture(scope="session")
def engine() -> Generator[Engine, None, None]:
    """Test veritabanını doğrular, uygulamayı ona yönlendirir ve şemayı kurar."""
    try:
        test_url = get_safe_test_url(get_settings())
    except UnsafeTestDatabaseError as exc:
        pytest.exit(f"Testler durduruldu: {exc}", returncode=1)
    except ValidationError:
        pytest.exit("Testler durduruldu: .env ayarları eksik veya hatalı", returncode=1)

    test_engine = create_engine(
        test_url, pool_pre_ping=True, connect_args={"connect_timeout": 15}
    )
    with pytest.MonkeyPatch.context() as patch:
        # get_engine'i kullanan her modül test veritabanına yönlendirilir.
        for module in (app.core.database, app.main, app.scripts.seed):
            patch.setattr(module, "get_engine", lambda: test_engine)
        if database_identity(app.core.database.get_engine().url) != (
            database_identity(test_url)
        ):
            pytest.exit("Testler durduruldu: yönlendirme doğrulanamadı", returncode=1)

        config = Config(str(PROJECT_ROOT / "alembic.ini"))
        try:
            with test_engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
        except OperationalError:
            # Hata metni sunucu adını içerebilir, bu yüzden gösterilmez.
            pytest.exit(
                "Testler durduruldu: test veritabanına bağlanılamadı", returncode=1
            )

        yield test_engine
    test_engine.dispose()


@pytest.fixture
def connection(engine: Engine) -> Generator[Connection, None, None]:
    """Testin bütün değişikliklerini sonunda geri alan bağlantı."""
    with engine.connect() as test_connection:
        transaction = test_connection.begin()
        try:
            yield test_connection
        finally:
            transaction.rollback()


def open_session(connection: Connection) -> Session:
    # Uygulamanın commit ve rollback işlemleri yalnızca savepoint'leri etkiler.
    return Session(bind=connection, join_transaction_mode="create_savepoint")


@pytest.fixture
def session(connection: Connection) -> Generator[Session, None, None]:
    with open_session(connection) as test_session:
        yield test_session


@pytest.fixture
def client(connection: Connection) -> Generator[TestClient, None, None]:
    def override_session() -> Generator[Session, None, None]:
        # Gerçek uygulamadaki gibi her istek kendi oturumunu kullanır.
        with open_session(connection) as request_session:
            yield request_session

    app.main.app.dependency_overrides[get_session] = override_session
    try:
        yield TestClient(app.main.app)
    finally:
        app.main.app.dependency_overrides.clear()


@pytest.fixture
def make_user(session: Session) -> UserFactory:
    numbers = count(1)

    def factory(
        role: UserRole = UserRole.CUSTOMER, is_active: bool = True
    ) -> User:
        user = User(
            email=f"kullanici{next(numbers)}@example.com",
            full_name="Test Kullanıcısı",
            phone="05550000000",
            hashed_password="girişte kullanılmaz",
            role=role,
            is_active=is_active,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.commit()
        return user

    return factory


def auth_headers(user_id: int | None) -> Headers:
    assert user_id is not None
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


@pytest.fixture
def customer_headers(make_user: UserFactory, session: Session) -> Headers:
    headers = auth_headers(make_user().id)
    session.commit()
    return headers


@pytest.fixture
def admin_headers(make_user: UserFactory, session: Session) -> Headers:
    headers = auth_headers(make_user(role=UserRole.ADMIN).id)
    session.commit()
    return headers
