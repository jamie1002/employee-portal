"""≒ Node 版 services/workday.service.js。"""
from app.repositories import holiday as holiday_repository
from app.utils.datetime_utils import is_weekend


async def is_workday(date_str: str, conn=None) -> bool:
    """判斷指定日期是否為工作日：非週六日、且不在 holidays 表中。"""
    if is_weekend(date_str):
        return False
    is_holiday = await holiday_repository.exists(date_str, conn=conn)
    return not is_holiday
