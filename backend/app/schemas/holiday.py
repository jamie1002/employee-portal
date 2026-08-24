"""≒ Node 版 validators/holiday.schema.js。"""
from app.schemas.common import parse_date_str, require_str


def parse_create_holiday(data: dict) -> dict:
    holiday_date = parse_date_str(data, "holiday_date")
    name = require_str(data, "name", "請填寫假日名稱").strip()
    return {"holiday_date": holiday_date, "name": name}
