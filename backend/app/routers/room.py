"""≒ Node 版 routes/room.routes.js + controllers/room.controller.js。"""
from fastapi import APIRouter, Depends

from app.middleware.auth import get_current_user
from app.repositories import room as room_repository

router = APIRouter()


@router.get("/rooms", status_code=200)
async def list_rooms(current_user: dict = Depends(get_current_user)):
    rooms = await room_repository.find_all()
    return {"rooms": rooms}
