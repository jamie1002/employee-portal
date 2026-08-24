"""集中的時區工具（≒ Node 版 utils/datetime.js）。

核心原則（見 SPEC.md §5.1）：存 UTC、算用台北、顯示用台北。
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.config.settings import settings

DEFAULT_TIMEZONE = settings.APP_TIMEZONE or "Asia/Taipei"


@dataclass
class ZonedParts:
    year: int
    month: int
    day: int
    hour: int = 0
    minute: int = 0
    second: int = 0


def _ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def get_business_date(moment: datetime | None = None, tz: str = DEFAULT_TIMEZONE) -> str:
    """取得指定時間點在目標時區下的營業日（YYYY-MM-DD）。"""
    moment = _ensure_aware(moment) if moment else datetime.now(timezone.utc)
    local = moment.astimezone(ZoneInfo(tz))
    return local.strftime("%Y-%m-%d")


def to_taipei(moment: datetime | None = None, tz: str = DEFAULT_TIMEZONE) -> ZonedParts:
    """將時間點轉為目標時區下的各欄位數值。"""
    moment = _ensure_aware(moment) if moment else datetime.now(timezone.utc)
    local = moment.astimezone(ZoneInfo(tz))
    return ZonedParts(
        year=local.year, month=local.month, day=local.day,
        hour=local.hour, minute=local.minute, second=local.second,
    )


def format_time(moment: datetime | None = None, tz: str = DEFAULT_TIMEZONE) -> str:
    """格式化為目標時區下的 HH:mm:ss 字串。"""
    parts = to_taipei(moment, tz)
    return f"{parts.hour:02d}:{parts.minute:02d}:{parts.second:02d}"


def zoned_time_to_utc(
    year: int, month: int, day: int, hour: int, minute: int, tz: str = DEFAULT_TIMEZONE
) -> datetime:
    """將指定時區下的「年月日時分」轉為對應的 UTC 時間點。"""
    local_dt = datetime(year, month, day, hour, minute, tzinfo=ZoneInfo(tz))
    return local_dt.astimezone(timezone.utc)


def is_weekend(date_str: str) -> bool:
    """純函式：判斷某個 YYYY-MM-DD 是否為週六或週日（曆法運算，與時區無關）。"""
    y, m, d = (int(part) for part in date_str.split("-"))
    return date(y, m, d).weekday() >= 5  # Monday=0 ... Sunday=6
