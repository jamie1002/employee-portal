"""≒ Node 版 validators/request.schema.js。"""
from app.config.settings import settings
from app.schemas.common import (
    parse_date_str,
    parse_datetime_field,
    parse_optional_datetime_field,
    require_str,
    validation_error,
)
from app.utils.app_error import AppError
from app.utils.datetime_utils import get_business_date, to_taipei

LEAVE_TYPES = ["事假", "病假", "特別休假", "公假"]
PUNCH_TYPES = ["in", "out", "both"]


def _is_half_hour_aligned(moment) -> bool:
    return to_taipei(moment, settings.APP_TIMEZONE).minute % 30 == 0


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
    start_time = parse_datetime_field(data, "start_time")
    end_time = parse_datetime_field(data, "end_time")
    reason = require_str(data, "reason", "請填寫加班事由")

    if end_time <= start_time:
        raise validation_error("結束時間必須晚於開始時間")
    if not _is_half_hour_aligned(start_time):
        raise validation_error("加班開始時間須為整點或半點（以半小時為單位）")
    if not _is_half_hour_aligned(end_time):
        raise validation_error("加班結束時間須為整點或半點（以半小時為單位）")

    # 加班最短時數門檻：以半小時為單位對齊後，兩個相異時刻的最小間隔本就恰為 0.5 小時，
    # 這裡明確檢查是作為獨立、可讀的業務規則防線（獨立 code，日後對齊規則調整也不受影響）。
    hours = (end_time - start_time).total_seconds() / 3600
    if hours < 0.5:
        raise AppError(400, "加班時數不得少於 0.5 小時（30 分鐘）", "OVERTIME_TOO_SHORT")

    return {"start_time": start_time, "end_time": end_time, "reason": reason}


def parse_request_query(params: dict) -> dict:
    status = params.get("status")
    if status is not None and status not in ("pending", "approved", "rejected"):
        raise validation_error("status 必須為 pending、approved 或 rejected")
    return {"status": status}
