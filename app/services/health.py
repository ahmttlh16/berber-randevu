import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.core.exceptions import DatabaseUnavailableError

logger = logging.getLogger(__name__)


def check_database(session: Session) -> None:
    try:
        session.scalar(text("SELECT 1"))
    except SQLAlchemyError as exc:
        # Hata metni sunucu ve kullanıcı adını içerebilir, yalnızca türü loglanır.
        logger.error("Veritabanı kontrolü başarısız: %s", type(exc).__name__)
        raise DatabaseUnavailableError from None
