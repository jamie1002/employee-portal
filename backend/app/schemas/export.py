"""批次三 #21：匯出模組（employees／attendance／room-bookings）。"""
from app.schemas.common import parse_optional_date_str, validation_error

EXPORT_KINDS = ("employees", "attendance", "room-bookings")

# 每種匯出類型可選欄位（key → 中文表頭），順序即為匯出時的欄位順序。
EXPORT_COLUMNS: dict[str, dict[str, str]] = {
    "employees": {
        "employee_no": "員工編號",
        "name": "姓名",
        "email": "電子郵件",
        "role": "角色",
        "department_name": "部門",
        "hire_date": "到職日",
        "extension_number": "分機",
    },
    "attendance": {
        "employee_no": "員工編號",
        "user_name": "姓名",
        "department_name": "部門",
        "punch_date": "日期",
        "punch_in_time": "上班時間",
        "punch_out_time": "下班時間",
        "status": "狀態",
        "work_hours": "工時",
    },
    "room-bookings": {
        "room_name": "場地",
        "booked_by_name": "借用人",
        "department_name": "部門",
        "title": "用途",
        "start_time": "開始時間",
        "end_time": "結束時間",
        "status": "狀態",
    },
}


def parse_export_kind(kind: str) -> str:
    if kind not in EXPORT_KINDS:
        raise validation_error(f"kind 必須為 {'、'.join(EXPORT_KINDS)} 其中之一")
    return kind


def _parse_nullable_positive_int(data: dict, field: str, message: str) -> int | None:
    if field not in data or data[field] is None:
        return None
    try:
        value = int(data[field])
    except (TypeError, ValueError):
        raise validation_error(message) from None
    if value <= 0:
        raise validation_error(message)
    return value


def _parse_bool(data: dict, field: str, message: str) -> bool:
    if field not in data or data[field] is None:
        return False
    value = data[field]
    if not isinstance(value, bool):
        raise validation_error(message)
    return value


def parse_export_request(kind: str, data: dict) -> dict:
    """columns 未提供或空陣列時視為「全選」；提供時僅接受合法欄位鍵，
    不合法欄位一律拒絕（前端不該送出這類請求，出現視為異常，不靜默忽略）。
    """
    allowed_columns = EXPORT_COLUMNS[kind]
    raw_columns = data.get("columns")
    if raw_columns is None or raw_columns == []:
        columns = list(allowed_columns.keys())
    else:
        if not isinstance(raw_columns, list) or not all(isinstance(c, str) for c in raw_columns):
            raise validation_error("columns 格式不正確")
        invalid = [c for c in raw_columns if c not in allowed_columns]
        if invalid:
            raise validation_error(f"不支援的欄位：{'、'.join(invalid)}")
        columns = raw_columns

    filters_raw = data.get("filters") or {}
    if not isinstance(filters_raw, dict):
        raise validation_error("filters 格式不正確")

    filters = {
        "department_id": _parse_nullable_positive_int(filters_raw, "department_id", "department_id 格式不正確"),
        "start_date": parse_optional_date_str(filters_raw, "start_date"),
        "end_date": parse_optional_date_str(filters_raw, "end_date"),
    }
    if kind == "attendance":
        filters["user_id"] = _parse_nullable_positive_int(filters_raw, "user_id", "user_id 格式不正確")
        # v1.4 需求一.3：勾選後回傳原始打卡時間（original_punch_in_time／
        # original_punch_out_time）而非補打卡覆蓋後的值，見 export.py 的 _project()。
        filters["raw"] = _parse_bool(filters_raw, "raw", "raw 必須為布林值")
    if kind == "room-bookings":
        filters["room_id"] = _parse_nullable_positive_int(filters_raw, "room_id", "room_id 格式不正確")

    return {"columns": columns, "filters": filters}
