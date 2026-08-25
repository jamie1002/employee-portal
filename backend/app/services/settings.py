"""≒ Node 版 services/settings.service.js。"""
from app.repositories import settings as settings_repository
from app.utils.app_error import AppError


async def get_settings() -> dict:
    result = await settings_repository.get_settings()
    if not result:
        raise AppError(500, "系統設定不存在", "SETTINGS_NOT_FOUND")
    return result


async def update_settings(
    work_start_time: str,
    work_end_time: str,
    grace_period_minutes: int,
    lunch_start_time: str,
    lunch_end_time: str,
) -> dict:
    updated = await settings_repository.update_settings(
        work_start_time, work_end_time, grace_period_minutes, lunch_start_time, lunch_end_time
    )
    if not updated:
        raise AppError(500, "系統設定更新失敗，請稍後再試", "SETTINGS_UPDATE_FAILED")
    return updated
