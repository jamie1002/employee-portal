"""≒ Node 版 services/overtimeRequest.service.js。"""
from app.repositories import request as request_repository
from app.services.leave_hours import calculate_overtime_hours
from app.utils.clock import get_virtual_now

TABLE = "overtime_requests"


async def create(user_id: int, start_time, end_time, reason: str) -> dict:
    hours = calculate_overtime_hours(start_time, end_time)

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
