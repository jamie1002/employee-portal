"""≒ Node 版 services/overtimeRequest.service.js。"""
from app.config.db import query
from app.config.settings import settings
from app.repositories import leave_request as leave_request_repository
from app.repositories import request as request_repository
from app.repositories import settings as settings_repository
from app.services import attendance_effective
from app.services.attendance import compute_expected_start, compute_leave_hours_for_date, compute_overtime_eligible_start
from app.services.leave_hours import calculate_overtime_hours
from app.services.workday import is_workday
from app.utils.app_error import AppError
from app.utils.clock import get_virtual_now
from app.utils.datetime_utils import to_taipei
from app.utils.pg_types import pg_date

TABLE = "overtime_requests"


def _pad(n: int) -> str:
    return str(n).zfill(2)


def _to_punch_date(moment, tz: str) -> str:
    parts = to_taipei(moment, tz)
    return f"{parts.year}-{_pad(parts.month)}-{_pad(parts.day)}"


def _format_taipei(moment, tz: str) -> str:
    parts = to_taipei(moment, tz)
    return f"{parts.month:02d}/{parts.day:02d} {parts.hour:02d}:{parts.minute:02d}"


async def _has_pending_request_covering(user_id: int, punch_date: str, tz: str) -> bool:
    """v1.5 需求：當天若有待審的請假或補打卡申請，代表正常工時尚未確定，
    必須先完成審核才能申請加班（使用者明確要求：先確認正常工時沒問題才能算加班）。
    """
    pending_punch = await query(
        "SELECT 1 FROM punch_requests WHERE user_id = $1 AND target_date = $2 AND status = 'pending'",
        user_id, pg_date(punch_date),
    )
    if pending_punch:
        return True

    pending_leave = await query(
        """SELECT 1 FROM leave_requests
           WHERE user_id = $1 AND status = 'pending'
             AND (start_time AT TIME ZONE $3)::date <= $2::date
             AND (end_time AT TIME ZONE $3)::date >= $2::date""",
        user_id, pg_date(punch_date), tz,
    )
    return bool(pending_leave)


async def create(user_id: int, start_time, end_time, reason: str) -> dict:
    tz = settings.APP_TIMEZONE
    work_settings = await settings_repository.get_settings()
    hours = calculate_overtime_hours(start_time, end_time, work_settings, tz)
    if hours <= 0:
        raise AppError(400, "加班時數不得少於 0.5 小時（30 分鐘）", "OVERTIME_TOO_SHORT")

    punch_date = _to_punch_date(start_time, tz)

    if await _has_pending_request_covering(user_id, punch_date, tz):
        raise AppError(
            400, "當天有待審核的請假或補打卡申請，請先完成審核再申請加班", "PENDING_REQUEST_BLOCKS_OVERTIME"
        )

    # 以生效出勤（見 attendance_effective.py）算出當天最早可認列加班的時間點；
    # 完全沒有出勤紀錄的日子不擋（可能是主管補登、或該日尚未有任何紀錄）。
    resolved = await attendance_effective.resolve_one(user_id, punch_date)
    if resolved and resolved.get("effective_punch_in_time"):
        workday = await is_workday(punch_date)
        expected_start = None
        leave_hours = 0.0
        if workday:
            leave_intervals = await leave_request_repository.find_approved_intervals_for_date(user_id, punch_date, tz)
            expected_start = compute_expected_start(punch_date, work_settings, tz, leave_intervals)
            leave_hours = compute_leave_hours_for_date(punch_date, leave_intervals, work_settings, tz)

        eligible_start = compute_overtime_eligible_start(
            resolved["effective_punch_in_time"], punch_date, work_settings, tz, workday,
            expected_start=expected_start, leave_hours=leave_hours,
        )
        if start_time < eligible_start:
            raise AppError(
                400,
                f"加班最早可從 {_format_taipei(eligible_start, tz)} 開始申請",
                "OVERTIME_STARTS_TOO_EARLY",
            )

    return await request_repository.create(
        TABLE,
        {
            "user_id": user_id,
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
