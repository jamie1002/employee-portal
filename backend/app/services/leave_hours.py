"""≒ Node 版 services/leaveHours.service.js。"""
from datetime import datetime, timedelta

from app.utils.datetime_utils import to_taipei, zoned_time_to_utc


def _time_string_to_seconds(time_string) -> int:
    parts = str(time_string).split(":")
    hour = int(parts[0])
    minute = int(parts[1])
    second = int(parts[2]) if len(parts) > 2 else 0
    return hour * 3600 + minute * 60 + second


def _seconds_to_hm(seconds: int) -> tuple[int, int]:
    return seconds // 3600, (seconds % 3600) // 60


def calculate_leave_hours(
    start_time: datetime, end_time: datetime, work_settings: dict, tz: str, holiday_dates: set[str] | None = None
) -> float:
    """純函式。將請假區間依台北時區逐日切分，跳過週六日與 holiday_dates 內的國定假日，
    每個工作日僅計入與表定工時的交集，負值（無交集）取 0，最後加總並四捨五入至小數點後兩位。
    """
    holiday_dates = holiday_dates or set()
    start_parts = to_taipei(start_time, tz)
    end_parts = to_taipei(end_time, tz)

    work_start_hour, work_start_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_start_time"]))
    work_end_hour, work_end_minute = _seconds_to_hm(_time_string_to_seconds(work_settings["work_end_time"]))

    total = timedelta(0)
    from datetime import date as date_cls

    cursor = date_cls(start_parts.year, start_parts.month, start_parts.day)
    last_day = date_cls(end_parts.year, end_parts.month, end_parts.day)

    while cursor <= last_day:
        day_of_week = cursor.weekday()  # Monday=0 ... Sunday=6
        date_str = cursor.strftime("%Y-%m-%d")

        if day_of_week < 5 and date_str not in holiday_dates:
            day_work_start = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, work_start_hour, work_start_minute, tz)
            day_work_end = zoned_time_to_utc(cursor.year, cursor.month, cursor.day, work_end_hour, work_end_minute, tz)

            lo = max(start_time, day_work_start)
            hi = min(end_time, day_work_end)

            if hi > lo:
                total += hi - lo

        cursor += timedelta(days=1)

    return round(total.total_seconds() / 3600 * 100) / 100


def calculate_overtime_hours(start_time: datetime, end_time: datetime) -> float:
    """純函式：加班時數即為區間長度，刻意不扣除週末，與請假時數計算規則不共用。"""
    diff = (end_time - start_time).total_seconds()
    return round(diff / 3600 * 100) / 100
