class AppError(Exception):
    """Servislerin fırlattığı, HTTP'den bağımsız hataların temel sınıfı."""

    default_message = "İşlem tamamlanamadı"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class DatabaseUnavailableError(AppError):
    default_message = "Veritabanına şu anda ulaşılamıyor, lütfen tekrar deneyin"


class AuthenticationError(AppError):
    default_message = "Geçersiz veya süresi dolmuş oturum"


class PermissionDeniedError(AppError):
    default_message = "Bu işlem için yetkiniz yok"


class NotFoundError(AppError):
    default_message = "Kayıt bulunamadı"


class InvalidRequestError(AppError):
    default_message = "İstek geçersiz"


class ConflictError(AppError):
    default_message = "İşlem mevcut kayıtlarla çakışıyor"
