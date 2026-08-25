"""≒ Node 版 services/leaveRequest.service.js。

v1.5：請假核准不再覆寫 attendances（見 README「出勤資料純衍生」技術決策）——
核准只更新申請單本身的狀態，出勤畫面的「生效狀態／工時」一律由
app/services/attendance_effective.py 於讀取時 join 已核准請假即時算出。
"""
from app.config.settings import settings
from app.repositories import holiday as holiday_repository
from app.repositories import request as request_repository
from app.repositories import settings as settings_repository
from app.services.leave_hours import calculate_leave_hours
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
