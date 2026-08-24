"""≒ Node 版 services/leaveQuota.service.js。"""
from app.config.db import query
from app.config.settings import settings
from app.repositories import settings as settings_repository
from app.services.attendance import daily_work_hours
from app.utils.datetime_utils import zoned_time_to_utc

# 事假／病假／公假採曆年制（每年 1/1 歸零），僅特別休假採到職週年制。
CALENDAR_YEAR_TYPES = {
    "事假": {"annual_days": 14},
    "病假": {"annual_days": 30},
    "公假": {"annual_days": None},  # 不設固定上限，只登記已使用時數
}


def _pad(n: int) -> str:
    return str(n).zfill(2)


def special_leave_days(total_months: int) -> int:
    """純函式：勞基法第 38 條特別休假天數對照表。
    total_months 為「該期間起點時」已滿的完整到職月數（例：滿 3 年整＝36）。
    """
    if total_months < 6:
        return 0
    if total_months < 12:
        return 3
    years = total_months // 12
    if years == 1:
        return 7
    if years == 2:
        return 10
    if 3 <= years < 5:
        return 14
    if 5 <= years < 10:
        return 15
    return min(15 + (years - 10), 30)


def _parse_date_parts(date_str: str) -> dict:
    year, month, day = (int(p) for p in date_str.split("-"))
    return {"year": year, "month": month, "day": day}


def _add_months_clamped(parts: dict, n: int) -> dict:
    """把 {year, month, day} 往後加 n 個月，日期超過該月天數上限時自動夾在月底。"""
    from datetime import date as date_cls

    total_month_index = (parts["month"] - 1) + n
    new_year = parts["year"] + total_month_index // 12
    new_month = (total_month_index % 12 + 12) % 12 + 1
    if new_month == 12:
        days_in_new_month = (date_cls(new_year + 1, 1, 1) - date_cls(new_year, 12, 1)).days
    else:
        days_in_new_month = (date_cls(new_year, new_month + 1, 1) - date_cls(new_year, new_month, 1)).days
    return {"year": new_year, "month": new_month, "day": min(parts["day"], days_in_new_month)}


def _months_since(hire_parts: dict, today_parts: dict) -> int:
    months = (today_parts["year"] - hire_parts["year"]) * 12 + (today_parts["month"] - hire_parts["month"])
    if today_parts["day"] < hire_parts["day"]:
        months -= 1
    return max(months, 0)


def current_special_leave_period(hire_date: str, today_date: str) -> dict:
    """算出「今天」所屬的特別休假到職週年制區間：[period_start, period_end) 與該區間的天數配額。"""
    hire_parts = _parse_date_parts(hire_date)
    today_parts = _parse_date_parts(today_date)
    months = _months_since(hire_parts, today_parts)

    if months < 6:
        return {"period_start": hire_parts, "period_end": _add_months_clamped(hire_parts, 6), "days": 0}
    if months < 12:
        return {
            "period_start": _add_months_clamped(hire_parts, 6),
            "period_end": _add_months_clamped(hire_parts, 12),
            "days": 3,
        }
    k = months // 12
    return {
        "period_start": _add_months_clamped(hire_parts, 12 * k),
        "period_end": _add_months_clamped(hire_parts, 12 * (k + 1)),
        "days": special_leave_days(12 * k),
    }


def _to_date_str(parts) -> str:
    if isinstance(parts, str):
        return parts
    return f"{parts['year']}-{_pad(parts['month'])}-{_pad(parts['day'])}"


async def _sum_approved_hours(user_id: int, leave_type: str, period_start, period_end, tz: str) -> float:
    start_parts = _parse_date_parts(_to_date_str(period_start))
    end_parts = _parse_date_parts(_to_date_str(period_end))
    period_start_utc = zoned_time_to_utc(start_parts["year"], start_parts["month"], start_parts["day"], 0, 0, tz)
    period_end_utc = zoned_time_to_utc(end_parts["year"], end_parts["month"], end_parts["day"], 0, 0, tz)

    rows = await query(
        """SELECT COALESCE(SUM(hours), 0) AS used_hours
           FROM leave_requests
           WHERE user_id = $1 AND leave_type = $2 AND status = 'approved'
             AND start_time >= $3 AND start_time < $4""",
        user_id, leave_type, period_start_utc, period_end_utc,
    )
    return float(rows[0]["used_hours"])


async def get_my_leave_quota(user: dict, today_date: str) -> list[dict]:
    """回傳使用者四種假別在「目前所屬計算週期」的配額／已用／剩餘時數。"""
    work_settings = await settings_repository.get_settings()
    hours_per_day = daily_work_hours(work_settings)
    tz = settings.APP_TIMEZONE
    today_parts = _parse_date_parts(today_date)
    calendar_year_start = {"year": today_parts["year"], "month": 1, "day": 1}
    calendar_year_end = {"year": today_parts["year"] + 1, "month": 1, "day": 1}

    results = []

    special_period = current_special_leave_period(user["hire_date"], today_date)
    special_quota_hours = round(special_period["days"] * hours_per_day * 100) / 100
    special_used_hours = await _sum_approved_hours(
        user["id"], "特別休假", special_period["period_start"], special_period["period_end"], tz
    )
    results.append(
        {
            "leave_type": "特別休假",
            "quota_hours": special_quota_hours,
            "used_hours": special_used_hours,
            "remaining_hours": round((special_quota_hours - special_used_hours) * 100) / 100,
            "period_start": _to_date_str(special_period["period_start"]),
            "period_end": _to_date_str(special_period["period_end"]),
        }
    )

    for leave_type, config in CALENDAR_YEAR_TYPES.items():
        used_hours = await _sum_approved_hours(user["id"], leave_type, calendar_year_start, calendar_year_end, tz)
        annual_days = config["annual_days"]
        quota_hours = None if annual_days is None else round(annual_days * hours_per_day * 100) / 100
        results.append(
            {
                "leave_type": leave_type,
                "quota_hours": quota_hours,
                "used_hours": used_hours,
                "remaining_hours": None if quota_hours is None else round((quota_hours - used_hours) * 100) / 100,
                "period_start": _to_date_str(calendar_year_start),
                "period_end": _to_date_str(calendar_year_end),
            }
        )

    return results
