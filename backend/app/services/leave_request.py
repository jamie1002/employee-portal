"""≒ Node 版 services/leaveRequest.service.js（v1.3 批次二 #12 新增 on_approve）。"""
from app.config.settings import settings
from app.repositories import attendance as attendance_repository
from app.repositories import holiday as holiday_repository
from app.repositories import leave_request as leave_request_repository
from app.repositories import request as request_repository
from app.repositories import settings as settings_repository
from app.services.attendance import (
    calculate_work_hours,
    compute_expected_start,
    compute_leave_hours_for_date,
    compute_normal_work_end,
    daily_work_hours,
    judge_early_leave,
    judge_status,
)
from app.services.leave_hours import calculate_leave_hours, calculate_leave_hours_by_day
from app.services.workday import is_workday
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
    'on_leave'；半天假等部分時段請假保留使用者實際打卡產生的原始出勤時間，但若當天
    已經有打卡紀錄，v1.4 需求五.4 起會重算 status／work_hours／is_early_leave——這筆
    請假核准後「當日應到班時間」可能改變（見 attendance.py 的 compute_expected_start()），
    先前打卡當下算出的遲到／工時判定已經過期，必須以核准後的最新請假狀態重算並覆蓋，
    否則「先打卡被判遲到 → 事後補請上午假並核准」的狀態永遠修不回來。尚未打卡的日子
    維持原樣：沒有出勤紀錄可修正，等使用者之後實際打卡時，punch_in()/punch_out() 本就
    會即時查詢已核准請假並套用正確判定，不需要在這裡搶先處理。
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
        if hours + 1e-9 >= full_day_threshold:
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
            continue

        await _recalculate_existing_attendance(conn, request["user_id"], date_str, work_settings, tz, now)


async def _recalculate_existing_attendance(conn, user_id: int, date_str: str, work_settings: dict, tz: str, now) -> None:
    """半天假核准後，若當天已有打卡紀錄（punch_in_time 存在），用核准後最新的請假狀態
    重算 status／work_hours／is_early_leave 並覆蓋；沒有打卡紀錄的日子不動。
    """
    existing = await attendance_repository.find_by_user_and_date(user_id, date_str, conn=conn)
    if not existing or not existing.get("punch_in_time"):
        return

    workday = await is_workday(date_str, conn=conn)
    punch_in_time = existing["punch_in_time"]
    punch_out_time = existing.get("punch_out_time")

    expected_start = None
    leave_hours = 0.0
    if workday:
        leave_intervals = await leave_request_repository.find_approved_intervals_for_date(user_id, date_str, tz, conn=conn)
        expected_start = compute_expected_start(date_str, work_settings, tz, leave_intervals)
        leave_hours = compute_leave_hours_for_date(date_str, leave_intervals, work_settings, tz)

    status = judge_status(punch_in_time, work_settings, tz, expected_start) if workday else existing["status"]
    work_hours = calculate_work_hours(
        punch_in_time, punch_out_time, date_str, work_settings, tz, workday,
        expected_start=expected_start, leave_hours=leave_hours,
    )

    is_early_leave = False
    if workday and punch_out_time:
        normal_end = compute_normal_work_end(punch_in_time, date_str, work_settings, tz, expected_start, leave_hours)
        is_early_leave = judge_early_leave(punch_out_time, normal_end, work_settings, workday)

    await attendance_repository.upsert_attendance(
        user_id, date_str, None, None, status, work_hours, now,
        is_early_leave=is_early_leave, merge=True, conn=conn,
    )
