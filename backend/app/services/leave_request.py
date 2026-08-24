"""≒ Node 版 services/leaveRequest.service.js（v1.3 批次二 #12 新增 on_approve）。"""
from app.config.settings import settings
from app.repositories import attendance as attendance_repository
from app.repositories import holiday as holiday_repository
from app.repositories import request as request_repository
from app.repositories import settings as settings_repository
from app.services.attendance import daily_work_hours
from app.services.leave_hours import calculate_leave_hours, calculate_leave_hours_by_day
from app.utils.app_error import AppError
from app.utils.clock import get_virtual_now
from app.utils.datetime_utils import to_taipei

TABLE = "leave_requests"


def _pad(n: int) -> str:
    return str(n).zfill(2)


async def create(user_id: int, leave_type: str, start_time, end_time, reason: str) -> dict:
    work_settings = await settings_repository.get_settings()

    start_parts = to_taipei(start_time, settings.APP_TIMEZONE)
    end_parts = to_taipei(end_time, settings.APP_TIMEZONE)
    from_date = f"{start_parts.year}-{_pad(start_parts.month)}-{_pad(start_parts.day)}"
    to_date = f"{end_parts.year}-{_pad(end_parts.month)}-{_pad(end_parts.day)}"
    holiday_dates = set(await holiday_repository.find_dates_in_range(from_date, to_date))

    hours = calculate_leave_hours(start_time, end_time, work_settings, settings.APP_TIMEZONE, holiday_dates)

    if hours <= 0:
        raise AppError(400, "所選區間不含任何工作日，無法計算請假時數", "VALIDATION_ERROR")

    return await request_repository.create(
        TABLE,
        {
            "user_id": user_id,
            "leave_type": leave_type,
            "start_time": start_time,
            "end_time": end_time,
            "hours": hours,
            "reason": reason,
            "created_at": await get_virtual_now(),
        },
    )


async def get_my_requests(user_id: int, status: str | None = None) -> list[dict]:
    return await request_repository.find_by_user(TABLE, user_id, status)


async def get_pending(reviewer: dict) -> list[dict]:
    return await request_repository.find_pending(TABLE, reviewer)


async def on_approve(conn, request: dict) -> None:
    """請假核准後比照補打卡的 UPSERT 覆蓋邏輯（見 punch_request.py 的 on_approve），
    對涵蓋的每個工作日 UPSERT attendances。同一個交易 conn、任一天失敗全部回滾
    （交易邊界由 request_review.py 的 with_transaction() 提供）。

    規則：只有「整天請假」（該日請假時數 >= 當日應工作時數）才把 status 蓋成
    'on_leave'；半天假等部分時段請假不觸碰當天的出勤紀錄，保留使用者實際打卡產生的
    原始狀態與工時——請假核准不該覆蓋掉員工當天真的有到班的紀錄。
    """
    work_settings = await settings_repository.get_settings(conn=conn)
    tz = settings.APP_TIMEZONE

    start_parts = to_taipei(request["start_time"], tz)
    end_parts = to_taipei(request["end_time"], tz)
    from_date = f"{start_parts.year}-{_pad(start_parts.month)}-{_pad(start_parts.day)}"
    to_date = f"{end_parts.year}-{_pad(end_parts.month)}-{_pad(end_parts.day)}"
    holiday_dates = set(await holiday_repository.find_dates_in_range(from_date, to_date, conn=conn))

    by_day = calculate_leave_hours_by_day(request["start_time"], request["end_time"], work_settings, tz, holiday_dates)
    full_day_threshold = daily_work_hours(work_settings)

    now = await get_virtual_now(conn=conn)
    for date_str, hours in by_day.items():
        if hours + 1e-9 < full_day_threshold:
            continue  # 半天假等部分時段請假：不觸碰當天出勤紀錄。

        rounded_hours = round(hours * 100) / 100
        await attendance_repository.upsert_attendance(
            request["user_id"],
            date_str,
            None,
            None,
            "on_leave",
            rounded_hours,
            now,
            merge=True,
            conn=conn,
        )
