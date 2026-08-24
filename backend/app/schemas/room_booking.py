"""≒ Node 版 validators/roomBooking.schema.js。"""
from app.config.settings import settings
from app.schemas.common import (
    parse_date_str,
    parse_datetime_field,
    parse_positive_int,
    require_str,
    validation_error,
)
from app.utils.datetime_utils import get_business_date


def parse_create_room_booking(data: dict) -> dict:
    room_id = parse_positive_int(data.get("room_id"), "請選擇場地")
    title = require_str(data, "title", "請填寫預約標題").strip()
    start_time = parse_datetime_field(data, "start_time")
    end_time = parse_datetime_field(data, "end_time")

    if end_time <= start_time:
        raise validation_error("結束時間必須晚於開始時間")

    # 單筆預約不得跨日：以台北時區判定起訖時間是否同一天。
    if get_business_date(start_time, settings.APP_TIMEZONE) != get_business_date(end_time, settings.APP_TIMEZONE):
        raise validation_error("單筆預約不得跨日")

    return {"room_id": room_id, "title": title, "start_time": start_time, "end_time": end_time}


def parse_room_booking_query(params: dict) -> dict:
    date_str = parse_date_str(params, "date")
    room_id_raw = params.get("room_id")
    room_id = parse_positive_int(room_id_raw, "room_id 格式不正確") if room_id_raw not in (None, "") else None
    status = params.get("status")
    if status is not None and status not in ("confirmed", "cancelled"):
        raise validation_error("status 必須為 confirmed 或 cancelled")
    return {"date": date_str, "room_id": room_id, "status": status}
