"""≒ Node 版 routes/settings.routes.js + controllers/settings.controller.js。"""
from fastapi import APIRouter, Body, Depends

from app.middleware.auth import get_current_user, require_roles
from app.schemas.settings import parse_update_settings
from app.services import settings as settings_service

router = APIRouter()


@router.get("/settings", status_code=200)
async def get_settings(current_user: dict = Depends(get_current_user)):
    result = await settings_service.get_settings()
    return {"settings": result}


@router.put("/settings", status_code=200)
async def update_settings(payload: dict = Body(default={}), current_user: dict = Depends(require_roles("admin"))):
    data = parse_update_settings(payload)
    result = await settings_service.update_settings(
        data["work_start_time"], data["work_end_time"], data["grace_period_minutes"],
        data["lunch_start_time"], data["lunch_end_time"],
    )
    return {"settings": result}
