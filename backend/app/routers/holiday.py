"""≒ Node 版 routes/holiday.routes.js + controllers/holiday.controller.js。

清單所有已登入角色皆可查（首頁/假別頁的行事曆顯示需要），新增/刪除僅限 admin 維護。
"""
from fastapi import APIRouter, Body, Depends, Response

from app.middleware.auth import get_current_user, require_roles
from app.schemas.holiday import parse_create_holiday
from app.services import holiday as holiday_service

router = APIRouter()


@router.get("/holidays", status_code=200)
async def list_holidays(current_user: dict = Depends(get_current_user)):
    holidays = await holiday_service.list_holidays()
    return {"holidays": holidays}


@router.post("/holidays", status_code=201)
async def create(payload: dict = Body(default={}), current_user: dict = Depends(require_roles("admin"))):
    data = parse_create_holiday(payload)
    holiday = await holiday_service.create_holiday(data["holiday_date"], data["name"])
    return {"holiday": holiday}


@router.delete("/holidays/{holiday_date}", status_code=204)
async def remove(holiday_date: str, current_user: dict = Depends(require_roles("admin"))):
    await holiday_service.delete_holiday(holiday_date)
    return Response(status_code=204)
