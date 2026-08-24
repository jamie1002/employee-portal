"""≒ Node 版 services/attendance.service.js。"""
from datetime import datetime, timedelta, timezone

from app.config.settings import settings
from app.repositories import attendance as attendance_repository
from app.repositories import settings as settings_repository
from app.services.workday import is_workday
from app.utils.app_error import AppError
from app.utils.datetime_utils import get_business_date, to_taipei, zoned_time_to_utc

LUNCH_BREAK = timedelta(hours=1)
OVERTIME_REST = timedelta(minutes=30)


def _time_string_to_seconds(time_string) -> int:
    parts = str(time_string).split(":")
    hour = int(parts[0])
    minute = int(parts[1])
    second = int(parts[2]) if len(parts) > 2 else 0
    return hour * 3600 + minute * 60 + second


def judge_status(punch_in_time: datetime, work_settings: dict, tz: str) -> str:
    """純函式。判定邊界為 <=：punch_in_time 等於截止時刻仍視為 normal。僅適用於工作日。"""
    parts = to_taipei(punch_in_time, tz)
    punch_in_seconds = parts.hour * 3600 + parts.minute * 60 + parts.second
    deadline_seconds = _time_string_to_seconds(work_settings["work_start_time"]) + work_settings["grace_period_minutes"] * 60
    return "normal" if punch_in_seconds <= deadline_seconds else "late"


def _lunch_window(punch_date: str, tz: str):
    year, month, day = (int(p) for p in punch_date.split("-"))
    lunch_start = zoned_time_to_utc(year, month, day, 12, 0, tz)
    lunch_end = zoned_time_to_utc(year, month, day, 13, 0, tz)
    return lunch_start, lunch_end


def _daily_target(work_settings: dict) -> timedelta:
    """當日應工作時數＝表定工時 - 1 小時午休，跟著 system_settings 連動。"""
    total_seconds = _time_string_to_seconds(work_settings["work_end_time"]) - _time_string_to_seconds(
        work_settings["work_start_time"]
    )
    target = timedelta(seconds=total_seconds) - LUNCH_BREAK
    return target if target > timedelta(0) else timedelta(0)


def daily_work_hours(work_settings: dict) -> float:
    """純函式：一個工作日等於幾小時，供 leave_quota 換算「天」為「小時」使用。"""
    return _daily_target(work_settings).total_seconds() / 3600


def compute_normal_work_end(punch_in_time: datetime, punch_date: str, work_settings: dict, tz: str) -> datetime:
    """純函式：從實際上班時間開始累積「當日應工作時數」（自動跳過 12:00–13:00 午休），
    回傳累積滿的那個時間點——即彈性工時下「今天的正常工時結束時間」。
    """
    target = _daily_target(work_settings)
    lunch_start, lunch_end = _lunch_window(punch_date, tz)
    start = punch_in_time

    if start >= lunch_end:
        return start + target
    if start >= lunch_start:
        return lunch_end + target
    before_lunch = lunch_start - start
    if before_lunch >= target:
        return start + target
    return lunch_end + (target - before_lunch)


def compute_overtime_eligible_start(
    punch_in_time: datetime, punch_date: str, work_settings: dict, tz: str, workday: bool = True
) -> datetime:
    """純函式：加班需與正常工時間隔至少 30 分鐘。非工作日沒有「正常工時」，
    整段在班時間都待認列，故直接以上班時間本身作為起點。
    """
    if not workday:
        return punch_in_time
    normal_end = compute_normal_work_end(punch_in_time, punch_date, work_settings, tz)
    return normal_end + OVERTIME_REST


def _effective_work(from_time: datetime, to_time: datetime, punch_date: str, tz: str) -> timedelta:
    if to_time <= from_time:
        return timedelta(0)
    lunch_start, lunch_end = _lunch_window(punch_date, tz)
    duration = to_time - from_time
    overlap_start = max(from_time, lunch_start)
    overlap_end = min(to_time, lunch_end)
    if overlap_end > overlap_start:
        duration -= overlap_end - overlap_start
    return duration


def calculate_work_hours(
    punch_in_time: datetime | None,
    punch_out_time: datetime | None,
    punch_date: str,
    work_settings: dict,
    tz: str,
    workday: bool = True,
) -> float | None:
    """純函式：算出當日 attendances.work_hours——只反映「正常工時」部分，扣除午休。
    工作日時，超過「正常工時結束時間」的部分不計入，需另外送加班申請經審核才算數。
    非工作日整段扣午休後的有效時間都計入，全部視為待認列的加班時間。
    """
    if not punch_in_time or not punch_out_time:
        return None

    capped_out_time = punch_out_time
    if workday:
        normal_end = compute_normal_work_end(punch_in_time, punch_date, work_settings, tz)
        if capped_out_time > normal_end:
            capped_out_time = normal_end

    duration = _effective_work(punch_in_time, capped_out_time, punch_date, tz)
    return round(duration.total_seconds() / 3600 * 100) / 100


def _with_punch_flags(record: dict) -> dict:
    return {
        **record,
        "has_punched_in": bool(record.get("punch_in_time")),
        "has_punched_out": bool(record.get("punch_out_time")),
    }


async def punch_in(user_id: int) -> dict:
    punch_date = get_business_date(tz=settings.APP_TIMEZONE)
    existing = await attendance_repository.find_by_user_and_date(user_id, punch_date)
    if existing and existing.get("punch_in_time"):
        raise AppError(409, "今日已完成上班打卡", "ALREADY_PUNCHED_IN")

    work_settings = await settings_repository.get_settings()
    punch_in_time = datetime.now(timezone.utc)
    workday = await is_workday(punch_date)
    status = judge_status(punch_in_time, work_settings, settings.APP_TIMEZONE) if workday else "holiday_work"
    punch_out_time = existing.get("punch_out_time") if existing else None
    work_hours = calculate_work_hours(
        punch_in_time, punch_out_time, punch_date, work_settings, settings.APP_TIMEZONE, workday
    )

    record = await attendance_repository.upsert_attendance(
        user_id, punch_date, punch_in_time, punch_out_time, status, work_hours
    )
    return {**_with_punch_flags(record), "is_workday": workday}


async def punch_out(user_id: int) -> dict:
    punch_date = get_business_date(tz=settings.APP_TIMEZONE)
    existing = await attendance_repository.find_by_user_and_date(user_id, punch_date)
    if not existing or not existing.get("punch_in_time"):
        raise AppError(400, "尚未完成上班打卡，無法進行下班打卡", "NOT_PUNCHED_IN")
    if existing.get("punch_out_time"):
        raise AppError(409, "今日已完成下班打卡", "ALREADY_PUNCHED_OUT")

    work_settings = await settings_repository.get_settings()
    punch_out_time = datetime.now(timezone.utc)
    workday = await is_workday(punch_date)
    work_hours = calculate_work_hours(
        existing["punch_in_time"], punch_out_time, punch_date, work_settings, settings.APP_TIMEZONE, workday
    )
    overtime_eligible_start = compute_overtime_eligible_start(
        existing["punch_in_time"], punch_date, work_settings, settings.APP_TIMEZONE, workday
    )

    record = await attendance_repository.upsert_attendance(
        user_id, punch_date, existing["punch_in_time"], punch_out_time, existing["status"], work_hours
    )
    return {
        **_with_punch_flags(record),
        "is_workday": workday,
        "overtime_eligible_start": overtime_eligible_start,
    }


async def get_today(user_id: int) -> dict:
    punch_date = get_business_date(tz=settings.APP_TIMEZONE)
    record = await attendance_repository.find_by_user_and_date(user_id, punch_date)
    workday = await is_workday(punch_date)

    if not record:
        return {
            "punch_date": punch_date,
            "punch_in_time": None,
            "punch_out_time": None,
            "status": None,
            "work_hours": None,
            "has_punched_in": False,
            "has_punched_out": False,
            "is_workday": workday,
        }

    return {**_with_punch_flags(record), "is_workday": workday}


async def get_my_records(user_id: int, start_date=None, end_date=None, page: int = 1, page_size: int = 20) -> dict:
    records = await attendance_repository.find_by_user(user_id, start_date, end_date, page, page_size)
    total = await attendance_repository.count_by_user(user_id, start_date, end_date)
    return {"records": records, "total": total, "page": page, "page_size": page_size}


async def get_all(user_id=None, department_id=None) -> list[dict]:
    return await attendance_repository.find_all(user_id, department_id)
