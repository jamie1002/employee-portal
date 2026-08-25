"""v1.5：compute_arrival_offset() 與 compute_normal_work_end() 封頂規則的純函式測試。
v1.6：偏移量由單向（只封頂遲到）改為雙向緩衝（早到也對稱處理）。

修正的 bug：
- v1.4 的「累積式」模型沒有上限，會讓極晚到班的人正常工時算到半夜，也會讓
  09:23 上班／18:23 下班這種輕微遲到被完整計滿 8 小時。改為
  `表定下班時間 + 到班偏移量`（偏移量值域 [-grace, +grace]）與累積式取較早值。
- v1.6 實測回報：08:48 上班／12:48 下班，若午休不跟著提前，會把「提早到班多做
  的時間」誤算進工時（3.20 小時而非 3.00）。改為 compute_arrival_offset() 允許
  負值，且新增 compute_work_start() 作為工時起算點——提早超過緩衝的部分不計入。
"""
from datetime import datetime, timedelta

from app.services.attendance import (
    compute_arrival_offset,
    compute_normal_work_end,
    compute_work_start,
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


# --- compute_arrival_offset：晚到（正值） ---


def test_offset_uncapped_when_within_grace():
    assert compute_arrival_offset(taipei("09:05:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=5)


def test_offset_capped_at_positive_grace():
    assert compute_arrival_offset(taipei("09:23:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=10)


def test_anchor_switches_to_lunch_end_once_arrival_reaches_lunch_start():
    # 12:02 到班（尚未過表定午休結束）→ 錨點推到 13:00，偏移量 clamp 為 0（不給負向）。
    assert compute_arrival_offset(taipei("12:02:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(0)


def test_offset_past_lunch_end_measured_from_lunch_end_and_capped():
    # 13:20 到班（已過表定午休結束）→ 錨點為午休結束 13:00，原始偏移 20 分鐘封頂為 10 分鐘。
    assert compute_arrival_offset(taipei("13:20:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=10)


def test_offset_respects_leave_adjusted_expected_start():
    # 已核准上午請假把 expected_start 推到 13:00；13:06 到班（緊接午休結束）→ 偏移 6 分鐘。
    expected_start = taipei("13:00:00")
    assert compute_arrival_offset(taipei("13:06:00"), PUNCH_DATE, SETTINGS, TZ, expected_start) == timedelta(minutes=6)


def test_offset_ignores_seconds():
    # 09:02:40 視同 09:02:00 → 偏移 2 分鐘，不受秒數影響。
    assert compute_arrival_offset(taipei("09:02:40"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=2)


# --- compute_arrival_offset：早到（負值，v1.6 新增） ---


def test_offset_negative_when_within_grace_early():
    # 08:55 上班（提早 5 分鐘，緩衝內）→ 偏移 -5 分鐘。
    assert compute_arrival_offset(taipei("08:55:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=-5)


def test_offset_capped_at_negative_grace():
    # 08:48 上班（提早 12 分鐘，超出緩衝）→ 偏移封頂在 -10 分鐘。
    assert compute_arrival_offset(taipei("08:48:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=-10)


def test_offset_far_early_still_capped_not_unbounded():
    # 07:00 上班（極早）→ 偏移仍封頂在 -10 分鐘，不會無上限地把午休往前推。
    assert compute_arrival_offset(taipei("07:00:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(minutes=-10)


def test_offset_zero_at_exact_expected_start():
    assert compute_arrival_offset(taipei("09:00:00"), PUNCH_DATE, SETTINGS, TZ) == timedelta(0)


# --- compute_work_start：工時起算點（v1.6 新增） ---


def test_work_start_equals_actual_when_on_time_or_late():
    assert compute_work_start(taipei("09:05:00"), PUNCH_DATE, SETTINGS, TZ) == taipei("09:05:00")
    assert compute_work_start(taipei("09:23:00"), PUNCH_DATE, SETTINGS, TZ) == taipei("09:23:00")


def test_work_start_bumped_up_when_early_beyond_grace():
    # 08:48 上班（提早超過緩衝 10 分鐘）→ 起算點墊高到 08:50，08:48–08:50 不計入工時。
    assert compute_work_start(taipei("08:48:00"), PUNCH_DATE, SETTINGS, TZ) == taipei("08:50:00")


def test_work_start_equals_actual_when_early_within_grace():
    # 08:55 上班（提早 5 分鐘，緩衝內）→ 起算點就是實際打卡時間，不墊高。
    assert compute_work_start(taipei("08:55:00"), PUNCH_DATE, SETTINGS, TZ) == taipei("08:55:00")


# --- compute_normal_work_end 封頂規則彙整（對應 A5 規則表） ---


def test_normal_end_rule_table():
    cases = [
        ("09:05:00", "18:05:00"),
        ("09:23:00", "18:10:00"),  # 遲到封頂：實測回報的 bug
        ("13:20:00", "18:10:00"),  # 已過午休、遲到封頂
        ("12:02:00", "18:00:00"),  # 到班於午休窗內、偏移 clamp 為 0
        ("14:00:00", "18:10:00"),  # 遠超寬限，封頂而非累積到半夜
        ("08:48:00", "17:50:00"),  # 提早超過緩衝：封頂式 = 18:00 - 10min（v1.6 新增）
        ("08:55:00", "17:55:00"),  # 提早在緩衝內（v1.6 新增）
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
        ("08:53:00", "17:45:00"),  # 遲到 23 分鐘，封頂在 15 分鐘寬限
        ("13:50:00", "17:45:00"),  # 已過午休（13:30），遲到 20 分鐘封頂為 15 分鐘
        ("12:32:00", "17:30:00"),  # 到班於午休窗內，偏移 clamp 為 0
        ("08:12:00", "17:15:00"),  # 提早 18 分鐘，超出 15 分鐘緩衝，封頂為 17:30-15min（v1.6）
    ]
    for arrival, expected in cases:
        assert compute_normal_work_end(taipei(arrival), PUNCH_DATE, custom, TZ) == taipei(expected), arrival
