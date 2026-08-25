"""v1.5：compute_arrival_delay() 與 compute_normal_work_end() 封頂規則的純函式測試。

修正的 bug：v1.4 的「累積式」模型沒有上限，會讓極晚到班的人正常工時算到半夜，
也會讓 09:23 上班／18:23 下班這種輕微遲到被完整計滿 8 小時。改為
`表定下班時間 + min(到班延遲量, grace_period_minutes)` 與累積式取較早值。
"""
from datetime import datetime, timedelta

from app.services.attendance import compute_arrival_delay, compute_normal_work_end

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


def test_delay_uncapped_when_within_grace():
    assert compute_arrival_delay(taipei("09:05:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=5)


def test_delay_capped_at_grace():
    assert compute_arrival_delay(taipei("09:23:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=10)


def test_delay_clamped_to_zero_when_early():
    assert compute_arrival_delay(taipei("08:30:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(0)


def test_anchor_switches_to_lunch_end_once_arrival_reaches_lunch_start():
    # 12:02 到班（尚未過表定午休結束）→ 錨點推到 13:00，延遲 clamp 為 0。
    assert compute_arrival_delay(taipei("12:02:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(0)


def test_delay_past_lunch_end_measured_from_lunch_end_and_capped():
    # 13:20 到班（已過表定午休結束）→ 錨點為午休結束 13:00，原始延遲 20 分鐘封頂為 10 分鐘。
    assert compute_arrival_delay(taipei("13:20:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=10)


def test_delay_respects_leave_adjusted_expected_start():
    # 已核准上午請假把 expected_start 推到 13:00；13:06 到班（緊接午休結束）→ 延遲 6 分鐘。
    expected_start = taipei("13:00:00")
    assert compute_arrival_delay(taipei("13:06:00"), PUNCH_DATE, SETTINGS, TZ, expected_start) == timedelta(minutes=6)


def test_delay_ignores_seconds():
    # 09:02:40 視同 09:02:00 → 延遲 2 分鐘，不受秒數影響。
    assert compute_arrival_delay(taipei("09:02:40"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=2)


# --- compute_normal_work_end 封頂規則彙整（對應 A3 規則表） ---


def test_normal_end_rule_table():
    cases = [
        ("09:05:00", "18:05:00"),
        ("09:23:00", "18:10:00"),  # 延遲封頂：實測回報的 bug
        ("13:20:00", "18:10:00"),  # 已過午休、延遲封頂
        ("12:02:00", "18:00:00"),  # 到班於午休窗內、延遲 clamp 為 0
        ("14:00:00", "18:10:00"),  # 遠超寬限，封頂而非累積到半夜
    ]
    for arrival, expected in cases:
        assert compute_normal_work_end(taipei(arrival), PUNCH_DATE, SETTINGS, TZ) == taipei(expected), arrival


def test_normal_end_rules_shift_with_non_default_settings():
    """驗證規則不寫死：整組考勤設定改成 08:30–17:30、寬限 15 分、午休 12:30–13:30，
    上面規則表的每一列都要跟著整體平移。"""
    custom = {
        "work_start_time": "08:30",
        "work_end_time": "17:30",
        "lunch_start_time": "12:30",
        "lunch_end_time": "13:30",
        "grace_period_minutes": 15,
    }
    cases = [
        ("08:35:00", "17:35:00"),
        ("08:53:00", "17:45:00"),  # 延遲 23 分鐘，封頂在 15 分鐘寬限
        ("13:50:00", "17:45:00"),  # 已過午休（13:30），延遲 20 分鐘封頂為 15 分鐘
        ("12:32:00", "17:30:00"),  # 到班於午休窗內，延遲 clamp 為 0
    ]
    for arrival, expected in cases:
        assert compute_normal_work_end(taipei(arrival), PUNCH_DATE, custom, TZ) == taipei(expected), arrival
