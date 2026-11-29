"""Başlangıç verilerini DATABASE_URL veritabanına ekler.

Çalıştırma: python -m app.scripts.seed
"""

import sys

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.exceptions import AppError
from app.schemas.user import UserCreate
from app.services.seed import seed_database


def main() -> int:
    try:
        settings = get_settings()
    except ValidationError as exc:
        # Girilen değerler yazdırılmaz, yalnızca hatalı ayarların adı gösterilir.
        names = {str(error["loc"][0]).upper() for error in exc.errors()}
        print(f"HATA: .env ayarları eksik veya hatalı: {', '.join(sorted(names))}")
        return 1
    if settings.admin_password is None:
        print("HATA: .env dosyasında ADMIN_PASSWORD tanımlı değil.")
        return 1

    try:
        admin = UserCreate(
            email=settings.admin_email,
            full_name="Yönetici",
            phone="0000000000",
            password=settings.admin_password,
        )
    except ValidationError as exc:
        # Girilen değerler yazdırılmaz, yalnızca hatalı ayarın adı gösterilir.
        fields = {error["loc"][0] for error in exc.errors(include_input=False)}
        if "email" in fields:
            print("HATA: ADMIN_EMAIL geçerli bir e-posta adresi olmalı.")
        if "password" in fields:
            print("HATA: ADMIN_PASSWORD 8-128 karakter olmalı.")
        return 1

    try:
        with Session(get_engine()) as session:
            added = seed_database(session, admin)
    except AppError as exc:
        print(f"HATA: {exc.message}")
        return 1
    except SQLAlchemyError as exc:
        # Hata metni bağlantı bilgisi veya kayıt değerleri içerebilir.
        print(f"HATA: Veritabanı işlemi başarısız ({type(exc).__name__}).")
        return 1

    for item in added:
        print(f"Eklendi: {item}")
    if not added:
        print("Tüm başlangıç verileri zaten var, değişiklik yapılmadı.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
