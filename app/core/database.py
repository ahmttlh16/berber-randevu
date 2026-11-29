from collections.abc import Generator
from functools import lru_cache

from sqlalchemy.engine import Engine
from sqlmodel import Session, create_engine

from app.core.config import get_settings, to_psycopg_url


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        to_psycopg_url(get_settings().database_url),
        # Neon boştayken uyuyabilir, kopmuş bağlantılar kullanılmadan önce yenilenir.
        pool_pre_ping=True,
        # Sorgu değerleri (ör. e-posta, şifre hash'i) hata loglarına yazılmaz.
        hide_parameters=True,
        connect_args={"connect_timeout": 10},
    )


def get_session() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session
