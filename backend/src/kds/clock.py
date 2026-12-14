"""Clock utilities using Europe/Istanbul local naive time."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")


def now() -> datetime:
    """Return current local naive datetime in Europe/Istanbul."""
    return datetime.now(ISTANBUL_TZ).replace(tzinfo=None)


def today() -> date:
    """Return current local date in Europe/Istanbul."""
    return now().date()
