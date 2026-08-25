"""≒ Node 版 services/punchRequest.service.js。"""
from app.config.db import query
from app.repositories import request as request_repository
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
