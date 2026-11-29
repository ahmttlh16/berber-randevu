import pytest

from app.core.config import Settings
from tests.db_guard import UnsafeTestDatabaseError, get_safe_test_url

MAIN = "postgresql://u:p@ep-main.eu.neon.tech/app?sslmode=require"


def make_settings(test_url: str | None) -> Settings:
    return Settings(
        _env_file=None,
        database_url=MAIN,
        test_database_url=test_url,
        jwt_secret_key="x" * 40,
    )


@pytest.mark.parametrize(
    "test_url",
    [
        None,
        MAIN,
        # Farklı kullanıcı, parametre, port yazımı ve büyük harf aynı veritabanıdır.
        "postgresql://other:x@EP-MAIN.eu.neon.tech:5432/app",
        "postgresql://u:p@ep-main-pooler.eu.neon.tech/app?sslmode=require",
    ],
)
def test_unsafe_test_database_is_rejected(test_url: str | None) -> None:
    with pytest.raises(UnsafeTestDatabaseError) as error:
        get_safe_test_url(make_settings(test_url))
    assert "neon.tech" not in str(error.value)


@pytest.mark.parametrize(
    "test_url",
    [
        "postgresql://u:p@ep-main.eu.neon.tech/app_test",
        "postgresql://u:p@ep-test.eu.neon.tech/app",
    ],
)
def test_separate_test_database_is_accepted(test_url: str) -> None:
    url = get_safe_test_url(make_settings(test_url))
    assert url.drivername == "postgresql+psycopg"
