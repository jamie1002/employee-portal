"""≒ Node 版 services/punchRequest.service.js。"""
from app.config.db import query
from app.repositories import attendance as attendance_repository
from app.repositories import leave_request as leave_request_repository
from app.repositories import request as request_repository
from app.repositories import settings as settings_repository
from app.services.attendance import (
    calculate_work_hours,
    compute_expected_start,
    compute_leave_hours_for_date,
    compute_normal_work_end,
    judge_early_leave,
    judge_status,
)
from app.services.workday import is_workday
from app.config.settings import settings
from app.utils.app_error import AppError
from app.utils.clock import get_virtual_now
from app.utils.pg_types import pg_date

TABLE = "punch_requests"


async def create(user_id: int, punch_type: str, target_date: str, requested_in_time, requested_out_time, reason: str) -> dict:
    """同一天已有一筆待審或已核准的補打卡申請時拒絕新增，避免同一天重複申請彼此打架。"""
    duplicate = await query(
        "SELECT 1 FROM punch_requests WHERE user_id = $1 AND target_date = $2 AND status IN ('pending', 'approved')",
        user_id, pg_date(target_date),
    )
    if duplicate:
        raise AppError(409, "這天已經有一筆待審或已核准的補打卡申請", "DUPLICATE_PUNCH_REQUEST")

    return await request_repository.create(
        TABLE,
        {
            "user_id": user_id,
            "target_date": target_date,
            "type": punch_type,
            "requested_in_time": requested_in_time,
            "requested_out_time": requested_out_time,
            "reason": reason,
            "created_at": await get_virtual_now(),
        },
    )


async def get_my_requests(user_id: int, status: str | None = None) -> list[dict]:
    return await request_repository.find_by_user(TABLE, user_id, status)


async def get_pending(reviewer: dict) -> list[dict]:
    return await request_repository.find_pending(TABLE, reviewer)


async def on_approve(conn, request: dict) -> dict:
    """核准後的出勤覆蓋：以同一交易 conn 讀取既有出勤紀錄，在應用層合併出「核准生效後」的
    上下班時間，用合併後的時間重算 status 與 work_hours。送進 upsert 的時間仍是申請單原始值
    （未指定的一側維持 None），交由 SQL 層的 COALESCE 與資料庫現況合併——這一層才是真正防止
    「僅補一側卻把另一側清空」的防線。status、work_hours、is_early_leave 則無條件採用重算結果。

    v1.4：status／work_hours 的判定基準改用 expected_start／leave_hours（見 attendance.py
    的 compute_expected_start()），涵蓋「當日已核准請假」對遲到判定與工時計算的影響。
    """
    existing = await attendance_repository.find_by_user_and_date(request["user_id"], request["target_date"], conn=conn)
    work_settings = await settings_repository.get_settings(conn=conn)

    merged_in_time = request.get("requested_in_time") or (existing.get("punch_in_time") if existing else None)
    merged_out_time = request.get("requested_out_time") or (existing.get("punch_out_time") if existing else None)
    workday = await is_workday(request["target_date"], conn=conn)

    expected_start = None
    leave_hours = 0.0
    if workday:
        leave_intervals = await leave_request_repository.find_approved_intervals_for_date(
            request["user_id"], request["target_date"], settings.APP_TIMEZONE, conn=conn
        )
        expected_start = compute_expected_start(request["target_date"], work_settings, settings.APP_TIMEZONE, leave_intervals)
        leave_hours = compute_leave_hours_for_date(request["target_date"], leave_intervals, work_settings, settings.APP_TIMEZONE)

    if not workday:
        status = "holiday_work"
    elif merged_in_time:
        status = judge_status(merged_in_time, work_settings, settings.APP_TIMEZONE, expected_start)
    else:
        status = existing["status"] if existing else "normal"

    work_hours = calculate_work_hours(
        merged_in_time, merged_out_time, request["target_date"], work_settings, settings.APP_TIMEZONE, workday,
        expected_start=expected_start, leave_hours=leave_hours,
    )

    is_early_leave = False
    if workday and merged_in_time and merged_out_time:
        normal_end = compute_normal_work_end(
            merged_in_time, request["target_date"], work_settings, settings.APP_TIMEZONE, expected_start, leave_hours
        )
        is_early_leave = judge_early_leave(merged_out_time, normal_end, work_settings, workday)

    now = await get_virtual_now(conn=conn)
    return await attendance_repository.upsert_attendance(
        request["user_id"],
        request["target_date"],
        request.get("requested_in_time"),
        request.get("requested_out_time"),
        status,
        work_hours,
        now,
        is_early_leave=is_early_leave,
        merge=True,
        conn=conn,
    )
