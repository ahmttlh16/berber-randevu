from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

APP_TIMEZONE = ZoneInfo("Europe/Istanbul")


def utc_now() -> datetime:
    return datetime.now(UTC)


def local_datetime(day: date, at: time = time.min) -> datetime:
    """İstanbul gün ve saatini UTC anına çevirir."""
    return datetime.combine(day, at, tzinfo=APP_TIMEZONE).astimezone(UTC)


def local_date(moment: datetime) -> date:
    return moment.astimezone(APP_TIMEZONE).date()
