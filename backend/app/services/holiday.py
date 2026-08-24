"""≒ Node 版 services/holiday.service.js。"""
import asyncpg

from app.repositories import holiday as holiday_repository
from app.utils.app_error import AppError


async def list_holidays() -> list[dict]:
    return await holiday_repository.find_all()


async def create_holiday(holiday_date: str, name: str) -> dict:
    try:
        return await holiday_repository.create(holiday_date, name)
    except asyncpg.UniqueViolationError:
        raise AppError(409, "這天已經登記為國定假日", "HOLIDAY_ALREADY_EXISTS") from None


async def delete_holiday(holiday_date: str) -> None:
    deleted = await holiday_repository.delete_by_date(holiday_date)
    if not deleted:
        raise AppError(404, "找不到該筆國定假日", "NOT_FOUND")
