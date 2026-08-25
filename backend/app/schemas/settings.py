"""≒ Node 版 validators/settings.schema.js。"""
import re

from app.schemas.common import validation_error

TIME_FORMAT_MESSAGE = "時間格式須為 HH:mm"
GRACE_PERIOD_RANGE_MESSAGE = "寬限分鐘數須為 0 到 240 之間的整數"
# 前端 SettingsPage.jsx 需顯示與此完全一致的訊息，兩處不同步會讓使用者收到矛盾提示。
END_TIME_MESSAGE = "下班時間必須晚於上班時間"
# v1.5：午休時間開放透過 API 設定（見 attendance.py 的到班延遲量／浮動午休一律讀
# system_settings，不可硬編碼），須確保「上班 < 午休開始 < 午休結束 < 下班」，
# 否則彈性工時演算法會算出負數或不合理的區間。
INTERVAL_ORDER_MESSAGE = "時間區間須符合「上班時間 < 午休開始 < 午休結束 < 下班時間」"

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _parse_time(data: dict, field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not _TIME_RE.match(value):
        raise validation_error(TIME_FORMAT_MESSAGE)
    return value


def parse_update_settings(data: dict) -> dict:
    work_start_time = _parse_time(data, "work_start_time")
    work_end_time = _parse_time(data, "work_end_time")
    lunch_start_time = _parse_time(data, "lunch_start_time")
    lunch_end_time = _parse_time(data, "lunch_end_time")

    grace_period_minutes = data.get("grace_period_minutes")
    if not isinstance(grace_period_minutes, int) or isinstance(grace_period_minutes, bool):
        raise validation_error(GRACE_PERIOD_RANGE_MESSAGE)
    if grace_period_minutes < 0 or grace_period_minutes > 240:
        raise validation_error(GRACE_PERIOD_RANGE_MESSAGE)

    if work_end_time <= work_start_time:
        raise validation_error(END_TIME_MESSAGE)
    if not (work_start_time < lunch_start_time < lunch_end_time < work_end_time):
        raise validation_error(INTERVAL_ORDER_MESSAGE)

    return {
        "work_start_time": work_start_time,
        "work_end_time": work_end_time,
        "grace_period_minutes": grace_period_minutes,
        "lunch_start_time": lunch_start_time,
        "lunch_end_time": lunch_end_time,
    }
