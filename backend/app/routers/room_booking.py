"""≒ Node 版 routes/roomBooking.routes.js + controllers/roomBooking.controller.js。"""
from fastapi import APIRouter, Body, Depends, Request

from app.middleware.auth import get_current_user, require_roles
from app.schemas.room_booking import parse_create_room_booking, parse_room_booking_query
from app.services import room_booking as room_booking_service
from app.utils.app_error import AppError

router = APIRouter()


def _parse_id(booking_id: str) -> int:
    try:
        return int(booking_id)
    except ValueError:
        raise AppError(404, "找不到該預約", "NOT_FOUND") from None


@router.post("/room-bookings", status_code=201)
async def create(payload: dict = Body(default={}), current_user: dict = Depends(get_current_user)):
    data = parse_create_room_booking(payload)
    booking = await room_booking_service.create_booking(
        current_user["id"], data["room_id"], data["title"], data["start_time"], data["end_time"]
    )
    return {"booking": booking}


@router.get("/room-bookings", status_code=200)
async def list_bookings(request: Request, current_user: dict = Depends(get_current_user)):
    parsed = parse_room_booking_query(dict(request.query_params))
    bookings = await room_booking_service.list_bookings(parsed["date"], parsed["room_id"], parsed["status"])
    return {"bookings": bookings}


@router.patch("/room-bookings/{booking_id}/cancel", status_code=200)
async def cancel(booking_id: str, current_user: dict = Depends(get_current_user)):
    booking = await room_booking_service.cancel_booking(_parse_id(booking_id), current_user)
    return {"booking": booking}


@router.delete("/room-bookings/{booking_id}", status_code=200)
async def remove(booking_id: str, current_user: dict = Depends(require_roles("admin"))):
    await room_booking_service.force_release(_parse_id(booking_id))
    return {"message": "已強制釋放該時段"}
