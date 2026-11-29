from datetime import UTC, datetime
from zoneinfo import ZoneInfo

APP_TIMEZONE = ZoneInfo("Europe/Istanbul")


def utc_now() -> datetime:
    return datetime.now(UTC)
