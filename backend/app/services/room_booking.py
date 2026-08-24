"""≒ Node 版 services/roomBooking.service.js。"""
from app.repositories import room as room_repository
from app.repositories import room_booking as room_booking_repository
from app.utils.app_error import AppError
from app.utils.datetime_utils import format_time


def _describe_conflict(conflict: dict) -> str:
    start = format_time(conflict["start_time"])[:5]
    end = format_time(conflict["end_time"])[:5]
    return f"{start}–{end}（{conflict['booked_by_name']}）"


def _conflict_message(conflicts: list[dict]) -> str:
    return f"此時段與既有預約衝突：{'、'.join(_describe_conflict(c) for c in conflicts)}"


async def create_booking(user_id: int, room_id: int, title: str, start_time, end_time) -> dict:
    """雙層防護第一層：先以 SELECT 預檢給出友善訊息，INSERT 時仍交由資料庫排除約束把關正確性。"""
    room = await room_repository.find_by_id(room_id)
    if not room:
        raise AppError(404, "找不到指定的場地", "NOT_FOUND")

    conflicts = await room_booking_repository.find_conflicts(room_id, start_time, end_time)
    if conflicts:
        raise AppError(409, _conflict_message(conflicts), "BOOKING_CONFLICT")

    return await room_booking_repository.create(room_id, user_id, title, start_time, end_time)


async def list_bookings(date: str, room_id: int | None = None, status: str | None = None) -> list[dict]:
    return await room_booking_repository.find_by_date(date, room_id, status or "confirmed")


async def cancel_booking(booking_id: int, actor: dict) -> dict:
    booking = await room_booking_repository.find_by_id(booking_id)
    if not booking:
        raise AppError(404, "找不到該預約", "NOT_FOUND")
    if booking["user_id"] != actor["id"] and actor["role"] != "admin":
        raise AppError(403, "僅能取消自己的預約", "FORBIDDEN")
    if booking["status"] == "cancelled":
        raise AppError(409, "該預約已被取消", "ALREADY_CANCELLED")

    return await room_booking_repository.cancel_by_id(booking_id)


async def force_release(booking_id: int) -> None:
    """僅供 admin 呼叫，語意為「此預約不該存在」，故實際刪除該列而非軟刪除。"""
    booking = await room_booking_repository.find_by_id(booking_id)
    if not booking:
        raise AppError(404, "找不到該預約", "NOT_FOUND")

    await room_booking_repository.delete_by_id(booking_id)
