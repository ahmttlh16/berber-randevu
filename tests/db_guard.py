from sqlalchemy.engine import URL

from app.core.config import Settings, to_psycopg_url


class UnsafeTestDatabaseError(Exception):
    """Testlerin güvenle çalışabileceği ayrı bir veritabanı yok."""


def database_identity(url: URL) -> tuple[str, int, str | None]:
    """Adresin gösterdiği veritabanı. Neon'un -pooler adresi aynı veritabanıdır."""
    endpoint, dot, domain = (url.host or "").lower().partition(".")
    return endpoint.removesuffix("-pooler") + dot + domain, url.port or 5432, url.database


def get_safe_test_url(settings: Settings) -> URL:
    # Hata mesajlarına bağlantı adresi eklenmez.
    if settings.test_database_url is None:
        raise UnsafeTestDatabaseError("TEST_DATABASE_URL tanımlı değil")
    test_url = to_psycopg_url(settings.test_database_url)
    main_url = to_psycopg_url(settings.database_url)
    if database_identity(test_url) == database_identity(main_url):
        raise UnsafeTestDatabaseError(
            "TEST_DATABASE_URL ile DATABASE_URL aynı veritabanını gösteriyor"
        )
    return test_url
