"""批次三 #16：出勤 work_hours 計算的午休區間跟隨實際 punch_in_time 浮動。"""
from datetime import datetime

from app.services.attendance import calculate_work_hours, compute_normal_work_end

SETTINGS = {
    "work_start_time": "09:00",
    "work_end_time": "18:00",
    "lunch_start_time": "12:00",
    "lunch_end_time": "13:00",
}
TZ = "Asia/Taipei"
PUNCH_DATE = "2026-03-04"  # 週三


def taipei(hms: str) -> datetime:
    return datetime.fromisoformat(f"{PUNCH_DATE}T{hms}+08:00")


def test_on_time_arrival_lunch_shifts_by_same_offset():
    # 09:10 上班（10 分鐘偏移）→ 午休浮動為 12:10–13:10；正常工時結束於 18:10
    # （09:10–12:10 的 3h ＋ 13:10–18:10 的 5h = 8h）。
    normal_end = compute_normal_work_end(taipei("09:10:00"), PUNCH_DATE, SETTINGS, TZ)
    assert normal_end == taipei("18:10:00")


def test_early_arrival_lunch_not_pulled_earlier():
    # 08:00 上班（早到，偏移 clamp 為 0）→ 午休維持表定 12:00–13:00，不往前推到 11:00。
    normal_end = compute_normal_work_end(taipei("08:00:00"), PUNCH_DATE, SETTINGS, TZ)
    # 08:00–12:00 的 4h ＋ 13:00–17:00 的 4h = 8h。
    assert normal_end == taipei("17:00:00")


def test_late_arrival_still_gets_lunch_deducted():
    """關鍵行為變更：14:00 上班（已過表定午休）→ 浮動午休仍在 17:00–18:00 扣除，
    而非舊版「已過午休就不扣」的邏輯（那會讓極晚到的人白賺 1 小時）。
    """
    normal_end = compute_normal_work_end(taipei("14:00:00"), PUNCH_DATE, SETTINGS, TZ)
    # 14:00 上班，偏移 5 小時 → 浮動午休 17:00–18:00；14:00–17:00 的 3h ＋ 18:00 起
    # 補滿剩下 5h → 23:00。
    assert normal_end == taipei("23:00:00")


def test_work_hours_matches_normal_end_for_late_arrival():
    hours = calculate_work_hours(taipei("14:00:00"), taipei("23:00:00"), PUNCH_DATE, SETTINGS, TZ, True)
    assert hours == 8.0


def test_punch_out_during_shifted_lunch_not_counted():
    # 10:00 上班（偏移 1 小時）→ 浮動午休 13:00–14:00；13:30 下班應落在午休中，
    # 有效工時 = 10:00–13:00 的 3h（午休尚未結束就下班，午休本身不計入工時）。
    hours = calculate_work_hours(taipei("10:00:00"), taipei("13:30:00"), PUNCH_DATE, SETTINGS, TZ, True)
    assert hours == 3.0
