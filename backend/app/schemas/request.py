"""≒ Node 版 validators/request.schema.js。"""
from app.config.settings import settings
from app.schemas.common import (
    parse_date_str,
    parse_datetime_field,
    parse_optional_datetime_field,
    require_str,
    validation_error,
)
from app.utils.datetime_utils import get_business_date

LEAVE_TYPES = ["事假", "病假", "特別休假", "公假"]
PUNCH_TYPES = ["in", "out", "both"]


def parse_create_punch_request(data: dict, now) -> dict:
    """now 由呼叫端（router）傳入 get_virtual_now() 的結果，「不得為未來日期」的判斷才會
    跟著虛擬時鐘走，而不是抓 datetime.now()（見批次三 #19，app/utils/clock.py）。
    """
    punch_type = data.get("type")
    if punch_type not in PUNCH_TYPES:
        raise validation_error("type 必須為 in、out 或 both")

    target_date = parse_date_str(data, "target_date")
    requested_in_time = parse_optional_datetime_field(data, "requested_in_time")
    requested_out_time = parse_optional_datetime_field(data, "requested_out_time")
    reason = require_str(data, "reason", "請填寫申請理由")

    if punch_type == "in" and not requested_in_time:
        raise validation_error("補上班卡必須提供 requested_in_time")
    if punch_type == "out" and not requested_out_time:
        raise validation_error("補下班卡必須提供 requested_out_time")
    if punch_type == "both" and not (requested_in_time and requested_out_time):
        raise validation_error("同時補上下班卡須提供 requested_in_time 與 requested_out_time")
    if punch_type == "both" and requested_in_time and requested_out_time:
        if requested_out_time <= requested_in_time:
            raise validation_error("下班時間必須晚於上班時間")

    if target_date > get_business_date(now, tz=settings.APP_TIMEZONE):
        raise validation_error("補打卡日期不得為未來日期")

    return {
        "type": punch_type,
        "target_date": target_date,
        "requested_in_time": requested_in_time,
        "requested_out_time": requested_out_time,
        "reason": reason,
    }


def parse_create_leave_request(data: dict) -> dict:
    leave_type = data.get("leave_type")
    if leave_type not in LEAVE_TYPES:
        raise validation_error(f"leave_type 必須為 {'、'.join(LEAVE_TYPES)} 其中之一")

    start_time = parse_datetime_field(data, "start_time")
    end_time = parse_datetime_field(data, "end_time")

    # 特別休假（年假）是員工自己的權益假別，不強制填理由；其餘假別仍為必填。
    if leave_type == "特別休假":
        reason_raw = data.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""
    else:
        reason = require_str(data, "reason", "請填寫申請理由")

    if end_time <= start_time:
        raise validation_error("結束時間必須晚於開始時間")

    return {"leave_type": leave_type, "start_time": start_time, "end_time": end_time, "reason": reason}


def parse_create_overtime_request(data: dict) -> dict:
    """v1.5：不再鎖死起訖時間必須對齊整點／半點——使用者實測回報 18:40–21:10 這種
    真實加班區間會被卡住。改為不限制輸入時間，時數改在 calculate_overtime_hours()
    以 30 分鐘為單位無條件捨去（見 leave_hours.py），不足 30 分鐘的部分不計入。
    """
    start_time = parse_datetime_field(data, "start_time")
    end_time = parse_datetime_field(data, "end_time")
    reason = require_str(data, "reason", "請填寫加班事由")

    if end_time <= start_time:
        raise validation_error("結束時間必須晚於開始時間")

    return {"start_time": start_time, "end_time": end_time, "reason": reason}


def parse_request_query(params: dict) -> dict:
    status = params.get("status")
    if status is not None and status not in ("pending", "approved", "rejected"):
        raise validation_error("status 必須為 pending、approved 或 rejected")
    return {"status": status}
