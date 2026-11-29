class AppError(Exception):
    """Servislerin fırlattığı, HTTP'den bağımsız hataların temel sınıfı."""


class DatabaseUnavailableError(AppError):
    """Veritabanına ulaşılamadı."""
