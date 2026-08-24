"""≒ Node 版 routes/demo.routes.js + controllers/demo.controller.js。"""
from fastapi import APIRouter, Body, Depends

from app.middleware.auth import get_current_user, require_roles
from app.schemas.common import parse_datetime_field, validation_error
from app.services import demo as demo_service
from app.utils.clock import CLAMP_MAX, CLAMP_MIN, get_virtual_now, set_virtual_now

router = APIRouter()


@router.post("/demo/reset", status_code=200)
async def reset(current_user: dict = Depends(require_roles("admin"))):
    counts = await demo_service.reset_demo_data()
    return {"counts": counts}


@router.get("/demo/clock", status_code=200)
async def get_clock(current_user: dict = Depends(get_current_user)):
    """任何已登入角色都可查詢目前展示虛擬時間，不限管理者。"""
    return {"virtual_now": await get_virtual_now(), "min": CLAMP_MIN, "max": CLAMP_MAX}


@router.put("/demo/clock", status_code=200)
async def update_clock(payload: dict = Body(default={}), current_user: dict = Depends(get_current_user)):
    """任何已登入角色都可調整展示虛擬時間，供多人展示情境下各自體驗不同進度使用。
    實際寫入值會依 set_virtual_now() 內部的 clamp 規則限制在展示範圍內，超出範圍不視為錯誤。
    """
    if "virtual_now" not in payload:
        raise validation_error("virtual_now 為必填欄位")
    new_now = parse_datetime_field(payload, "virtual_now")
    await set_virtual_now(new_now)
    return {"virtual_now": await get_virtual_now(), "min": CLAMP_MIN, "max": CLAMP_MAX}
