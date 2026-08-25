"""批次三 #16 + v1.5 重訂 + v1.6 雙向緩衝：出勤 work_hours 計算的浮動午休與正常工時
結束時間封頂。

v1.5 修正：v1.4 的「從實際上班時間累積滿應工時」模型沒有任何上限，會讓極晚到班的人
正常工時算到半夜，也會讓 09:23 上班／18:23 下班這種輕微遲到被完整計滿 8 小時
（實測回報的 bug）。改為「表定下班時間 + 到班偏移量」（偏移量值域 [-grace, +grace]）與
「累積式」兩者取較早值，詳見 attendance.py 的 compute_normal_work_end()。

v1.6 修正：提早到班原本一律 clamp 為 0（午休不跟著提前），導致 08:48 上班、
12:48 下班被算成 3.2 小時而非 3.00（實際被扣的午休只有 48 分鐘）。改為偏移量
可為負、且新增 compute_work_start() 作為工時起算點，提早超過緩衝的部分不計入。
"""
from datetime import datetime

from app.services.attendance import calculate_work_hours, compute_normal_work_end

SETTINGS = {
    "work_start_time": "09:00",
    "work_end_time": "18:00",
    "lunch_start_time": "12:00",
    "lunch_end_time": "13:00",
    "grace_period_minutes": 10,
}
TZ = "Asia/Taipei"
PUNCH_DATE = "2026-03-04"  # 週三


def taipei(hms: str) -> datetime:
    return datetime.fromisoformat(f"{PUNCH_DATE}T{hms}+08:00")


def test_on_time_arrival_lunch_shifts_by_same_offset():
    # 09:10 上班（10 分鐘偏移，恰等於寬限上限）→ 午休浮動為 12:10–13:10；
    # 正常工時結束於 18:10（09:10–12:10 的 3h ＋ 13:10–18:10 的 5h = 8h）。
    normal_end = compute_normal_work_end(taipei("09:10:00"), PUNCH_DATE, SETTINGS, TZ)
    assert normal_end == taipei("18:10:00")


def test_early_arrival_lunch_pulled_earlier_but_capped_at_grace():
    """v1.6 行為變更：08:00 上班（提早 1 小時，遠超緩衝 10 分鐘）→ 偏移封頂在
    -10 分鐘，午休浮動為 11:50–12:50，正常工時結束為 18:00-10min=17:50
    （不是把整段提早的時間都算進工時；提早超過緩衝的部分要認列請走加班申請）。
    """
    normal_end = compute_normal_work_end(taipei("08:00:00"), PUNCH_DATE, SETTINGS, TZ)
    assert normal_end == taipei("17:50:00")


def test_moderate_early_arrival_lunch_shifts_by_same_offset():
    """實測回報的 bug：08:48 上班／12:48 下班，提早 12 分鐘（超出緩衝 10 分鐘），
    工時起算點墊高到 08:50、午休浮動為 11:50–12:50，工時應為 3.00（現況誤算 3.20）。
    """
    hours = calculate_work_hours(taipei("08:48:00"), taipei("12:48:00"), PUNCH_DATE, SETTINGS, TZ, True)
    assert hours == 3.00


def test_slight_early_arrival_within_grace_lunch_shifts_exactly():
    # 08:55 上班／12:55 下班（提早 5 分鐘，緩衝內，不封頂）→ 午休浮動為 11:55–12:55，工時 3.00。
    hours = calculate_work_hours(taipei("08:55:00"), taipei("12:55:00"), PUNCH_DATE, SETTINGS, TZ, True)
    assert hours == 3.00


def test_late_arrival_capped_at_grace_not_pushed_to_midnight():
    """關鍵行為變更（v1.5 修正 v1.4 的 bug）：14:00 上班（已過表定午休，遠超過寬限）
    → 正常工時結束封頂在「表定下班時間 + 寬限分鐘」= 18:10，而非舊版一路浮動累積
    到 23:00（那會讓極晚到班的人正常工時算到半夜）。
    """
    normal_end = compute_normal_work_end(taipei("14:00:00"), PUNCH_DATE, SETTINGS, TZ)
    assert normal_end == taipei("18:10:00")


def test_moderate_late_arrival_capped_not_full_8_hours():
    """實測回報的 bug：09:23 上班／18:23 下班，狀態判定遲到沒錯，但工時不應算滿 8 小時
    ——正常工時應封頂在 18:10（09:00 + 10 分鐘寬限），工時應為 7.78。
    """
    normal_end = compute_normal_work_end(taipei("09:23:00"), PUNCH_DATE, SETTINGS, TZ)
    assert normal_end == taipei("18:10:00")

    hours = calculate_work_hours(taipei("09:23:00"), taipei("18:23:00"), PUNCH_DATE, SETTINGS, TZ, True)
    assert hours == 7.78


def test_arrival_during_lunch_without_leave_ends_at_scheduled_end_exactly():
    """無請假、12:02 到班（尚未過表定午休結束）→ 延遲 clamp 為 0，
    正常工時結束仍是表定下班時間 18:00 整，不因為到班時間落在午休窗內而順延。
    """
    normal_end = compute_normal_work_end(taipei("12:02:00"), PUNCH_DATE, SETTINGS, TZ)
    assert normal_end == taipei("18:00:00")

    hours = calculate_work_hours(taipei("12:02:00"), taipei("21:02:00"), PUNCH_DATE, SETTINGS, TZ, True)
    # 12:02–18:00 共 5h58m，扣除與午休窗 [12:02, 13:00] 的重疊 58 分鐘 = 5.00。
    assert hours == 5.00


def test_arrival_past_lunch_end_delay_capped_at_grace():
    # 沒請假，13:20 到班（已過表定午休結束）→ 錨點為午休結束 13:00，
    # 延遲 20 分鐘封頂為寬限 10 分鐘 → 正常工時結束 18:10。
    normal_end = compute_normal_work_end(taipei("13:20:00"), PUNCH_DATE, SETTINGS, TZ)
    assert normal_end == taipei("18:10:00")


def test_punch_out_after_capped_lunch_window_deducts_full_lunch():
    """10:00 上班——遲到 1 小時，但浮動午休的偏移量與正常工時封頂共用同一個
    `compute_arrival_offset()`，同樣封頂在寬限 10 分鐘，午休浮動為 12:10–13:10
    （v1.5：不再是舊版未封頂的整整 1 小時偏移，那會把午休推到 13:00–14:00）。
    13:30 下班已晚於浮動後的午休窗，完整 1 小時午休照常扣除：
    (12:10–10:00 的 2h10m) ＋ (13:30–13:10 的 20m) = 2.5h。
    """
    hours = calculate_work_hours(taipei("10:00:00"), taipei("13:30:00"), PUNCH_DATE, SETTINGS, TZ, True)
    assert hours == 2.5


def test_seconds_are_floored_before_calculating_hours():
    """秒數截斷（v1.5 修正）：09:02:40 上班、12:02:10 下班，扣秒數後應為完整 3.00 小時，
    而非帶秒直接相減得出的 2.99。"""
    hours = calculate_work_hours(taipei("09:02:40"), taipei("12:02:10"), PUNCH_DATE, SETTINGS, TZ, True)
    assert hours == 3.00


def test_non_default_settings_rules_shift_together():
    """驗證規則不寫死：把考勤設定整組改成 08:30–17:30、寬限 15 分、
    午休 12:30–13:30，09:23 上班（延遲 53 分鐘，遠超寬限）應封頂在
    08:30 + 15 分寬限 = 08:45，正常工時結束為 17:30 + 15 分 = 17:45。
    """
    custom_settings = {
        "work_start_time": "08:30",
        "work_end_time": "17:30",
        "lunch_start_time": "12:30",
        "lunch_end_time": "13:30",
        "grace_period_minutes": 15,
    }
    normal_end = compute_normal_work_end(taipei("09:23:00"), PUNCH_DATE, custom_settings, TZ)
    assert normal_end == taipei("17:45:00")
