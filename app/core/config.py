from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def to_psycopg_url(raw_url: SecretStr) -> URL:
    """Adresi psycopg 3 sürücüsüne çevirir, sslmode gibi parametreleri korur."""
    return make_url(raw_url.get_secret_value()).set(drivername="postgresql+psycopg")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        # Not Defteri dosyanın başına BOM ekleyebilir, utf-8-sig iki durumu da okur.
        env_file_encoding="utf-8-sig",
        # Boş bırakılan değişkenler tanımsız sayılır.
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr
    test_database_url: SecretStr | None = None
    jwt_secret_key: SecretStr
    # Yalnızca seed script'i kullanır, script bu değerleri kendisi doğrular.
    admin_email: str = "admin@example.com"
    admin_password: SecretStr | None = None

    @field_validator("database_url", "test_database_url")
    @classmethod
    def validate_postgres_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            drivername = make_url(value.get_secret_value()).drivername
        except Exception:
            # Asıl hata adresin bir parçasını içerebilir, bu yüzden zincirlenmez.
            raise ValueError("Geçerli bir bağlantı adresi değil") from None
        if drivername.split("+")[0] not in {"postgresql", "postgres"}:
            raise ValueError("Adres postgresql:// ile başlamalı")
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode("utf-8")) < 32:
            raise ValueError("Anahtar en az 32 bayt olmalı")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
