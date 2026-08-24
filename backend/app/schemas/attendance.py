"""≒ Node 版 validators/attendance.schema.js。"""
from app.schemas.common import parse_date_str, parse_optional_date_str, parse_optional_positive_int, validation_error


def parse_my_attendance_query(params: dict) -> dict:
    start_date = parse_optional_date_str(params, "start_date")
    end_date = parse_optional_date_str(params, "end_date")

    page_raw = params.get("page", 1)
    try:
        page = int(page_raw)
    except (TypeError, ValueError):
        raise validation_error("page 格式不正確") from None
    if page < 1:
        raise validation_error("page 必須大於等於 1")

    page_size_raw = params.get("page_size", 20)
    try:
        page_size = int(page_size_raw)
    except (TypeError, ValueError):
        raise validation_error("page_size 格式不正確") from None
    if page_size < 1 or page_size > 100:
        raise validation_error("page_size 必須介於 1 到 100 之間")

    return {"start_date": start_date, "end_date": end_date, "page": page, "page_size": page_size}


def parse_company_attendance_query(params: dict) -> dict:
    user_id = parse_optional_positive_int(params.get("user_id"), "user_id 格式不正確")
    department_id = parse_optional_positive_int(params.get("department_id"), "department_id 格式不正確")
    return {"user_id": user_id, "department_id": department_id}


def parse_attendance_changes_query(params: dict) -> dict:
    start_date = parse_date_str(params, "start_date")
    end_date = parse_date_str(params, "end_date")
    user_id = parse_optional_positive_int(params.get("user_id"), "user_id 格式不正確")
    department_id = parse_optional_positive_int(params.get("department_id"), "department_id 格式不正確")
    if end_date < start_date:
        raise validation_error("end_date 不得早於 start_date")
    return {"start_date": start_date, "end_date": end_date, "user_id": user_id, "department_id": department_id}
