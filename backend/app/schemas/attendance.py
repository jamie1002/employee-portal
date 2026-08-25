"""≒ Node 版 validators/attendance.schema.js。"""
from app.schemas.common import parse_date_str, parse_optional_date_str, parse_optional_positive_int, validation_error

# v1.5：狀態篩選比對的是「生效值」（見 attendance_effective.py），除了
# attendances.status 本身的列舉值，另加兩個衍生狀態：early_leave（早退）、
# missing_punch_out（忘記打下班卡）——這兩者在原始欄位上不存在對應的列舉值，
# 純粹是讀取時衍生的判定。
VALID_STATUS_FILTERS = {"normal", "late", "absent", "holiday_work", "on_leave", "early_leave", "missing_punch_out"}


def _parse_optional_status(params: dict) -> str | None:
    status = params.get("status")
    if status is None or status == "":
        return None
    if status not in VALID_STATUS_FILTERS:
        raise validation_error(f"status 必須為 {'、'.join(sorted(VALID_STATUS_FILTERS))} 其中之一")
    return status


def parse_my_attendance_query(params: dict) -> dict:
    start_date = parse_optional_date_str(params, "start_date")
    end_date = parse_optional_date_str(params, "end_date")
    status = _parse_optional_status(params)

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

    return {"start_date": start_date, "end_date": end_date, "status": status, "page": page, "page_size": page_size}


def parse_company_attendance_query(params: dict) -> dict:
    user_id = parse_optional_positive_int(params.get("user_id"), "user_id 格式不正確")
    department_id = parse_optional_positive_int(params.get("department_id"), "department_id 格式不正確")
    start_date = parse_optional_date_str(params, "start_date")
    end_date = parse_optional_date_str(params, "end_date")
    status = _parse_optional_status(params)
    return {
        "user_id": user_id, "department_id": department_id,
        "start_date": start_date, "end_date": end_date, "status": status,
    }


def parse_attendance_changes_query(params: dict) -> dict:
    start_date = parse_date_str(params, "start_date")
    end_date = parse_date_str(params, "end_date")
    user_id = parse_optional_positive_int(params.get("user_id"), "user_id 格式不正確")
    department_id = parse_optional_positive_int(params.get("department_id"), "department_id 格式不正確")
    if end_date < start_date:
        raise validation_error("end_date 不得早於 start_date")
    return {"start_date": start_date, "end_date": end_date, "user_id": user_id, "department_id": department_id}
