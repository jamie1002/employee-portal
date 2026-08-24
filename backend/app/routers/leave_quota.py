"""≒ Node 版 routes/leaveQuota.routes.js + controllers/leaveQuota.controller.js。"""
from fastapi import APIRouter, Depends

from app.config.settings import settings
from app.middleware.auth import get_current_user
from app.repositories import user as user_repository
from app.services import leave_quota as leave_quota_service
from app.utils.datetime_utils import get_business_date

router = APIRouter()


@router.get("/leave-quota/me", status_code=200)
async def get_mine(current_user: dict = Depends(get_current_user)):
    user = await user_repository.find_public_by_id(current_user["id"])
    today = get_business_date(tz=settings.APP_TIMEZONE)
    quota = await leave_quota_service.get_my_leave_quota(user, today)
    return {"quota": quota}
