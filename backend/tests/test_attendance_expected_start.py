"""v1.4 需求五.4：expected_start（當日應到班時間）純函式測試。"""
from datetime import datetime

from app.services.attendance import (
    compute_expected_start,
    compute_normal_work_end,
    judge_early_leave,
    judge_status,
)

SETTINGS = {
    "work_start_time": "09:00",
    "work_end_time": "18:00",
    "lunch_start_time": "12:00",
    "lunch_end_time": "13:00",
    "grace_period_minutes": 10,
}
TZ = "Asia/Taipei"
PUNCH_DATE = "2026-08-25"  # 週二


def taipei(hms: str) -> datetime:
    return datetime.fromisoformat(f"{PUNCH_DATE}T{hms}+08:00")


def test_no_leave_expected_start_equals_scheduled_start():
    assert compute_expected_start(PUNCH_DATE, SETTINGS, TZ) == taipei("09:00:00")


def test_leave_covering_scheduled_start_to_lunch_pushes_past_lunch():
    # 09:00–12:00 已核准請假從表定上班時間起連續涵蓋 → 推到 12:00 → 落在午休內 → 推到 13:00。
    leave_intervals = [(taipei("09:00:00"), taipei("12:00:00"))]
    assert compute_expected_start(PUNCH_DATE, SETTINGS, TZ, leave_intervals) == taipei("13:00:00")


def test_leave_not_covering_scheduled_start_has_no_effect():
    # 請假 10:00–12:00 沒有從表定上班時間起連續涵蓋 → expected_start 不受影響。
    leave_intervals = [(taipei("10:00:00"), taipei("12:00:00"))]
    assert compute_expected_start(PUNCH_DATE, SETTINGS, TZ, leave_intervals) == taipei("09:00:00")


def test_full_day_leave_pushes_past_end_of_day():
    leave_intervals = [(taipei("09:00:00"), taipei("18:00:00"))]
    assert compute_expected_start(PUNCH_DATE, SETTINGS, TZ, leave_intervals) == taipei("18:00:00")


def test_judge_status_uses_expected_start_when_provided():
    # v1.6：判定粒度為分鐘，13:10 這一分鐘內（含 13:10:59）都算 normal，13:11 才算 late。
    expected_start = taipei("13:00:00")
    assert judge_status(taipei("13:06:00"), SETTINGS, TZ, expected_start) == "normal"
    assert judge_status(taipei("13:10:00"), SETTINGS, TZ, expected_start) == "normal"
    assert judge_status(taipei("13:10:59"), SETTINGS, TZ, expected_start) == "normal"
    assert judge_status(taipei("13:11:00"), SETTINGS, TZ, expected_start) == "late"


def test_morning_leave_then_afternoon_punch_normal_and_five_hours():
    """v1.4 需求五.4 完整情境：上午請假 3 小時（09:00–12:00，已核准），13:06 上班、
    18:06 下班——狀態應為 normal，工時應為 5 小時（不是誤算的 4 小時）。
    """
    expected_start = compute_expected_start(
        PUNCH_DATE, SETTINGS, TZ, [(taipei("09:00:00"), taipei("12:00:00"))]
    )
    assert expected_start == taipei("13:00:00")
    assert judge_status(taipei("13:06:00"), SETTINGS, TZ, expected_start) == "normal"

    normal_end = compute_normal_work_end(
        taipei("13:06:00"), PUNCH_DATE, SETTINGS, TZ, expected_start=expected_start, leave_hours=3.0
    )
    assert normal_end == taipei("18:06:00")
    assert not judge_early_leave(taipei("18:06:00"), normal_end, SETTINGS, True)


def test_early_leave_boundary():
    normal_end = taipei("18:00:00")
    # 早退緩衝比照上下班共用同一個 grace_period_minutes（10 分鐘）。
    assert judge_early_leave(taipei("17:50:00"), normal_end, SETTINGS, True) is False
    assert judge_early_leave(taipei("17:49:59"), normal_end, SETTINGS, True) is True


def test_early_leave_not_applicable_on_holiday_or_without_punch_out():
    normal_end = taipei("18:00:00")
    assert judge_early_leave(taipei("17:00:00"), normal_end, SETTINGS, False) is False
    assert judge_early_leave(None, normal_end, SETTINGS, True) is False
    assert judge_early_leave(taipei("17:00:00"), None, SETTINGS, True) is False
