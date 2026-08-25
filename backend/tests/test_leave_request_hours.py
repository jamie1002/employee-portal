"""≒ Node 版 leaveRequest.hours.test.js（v1.3 批次二 #11 更新為扣除午休後的期望值）。
SPEC §9.3 必測邊界：請假時數跨週末排除。

v1.6：工作時間窗套用 grace_period_minutes 緩衝（見 leave_hours.py 的
calculate_leave_hours_by_day）——實測回報：11:56 上班、17:56 下班的人請假
08:56–11:56 應為完整 3.00 小時，若窗口卡死在表定 09:00–18:00 會少算 4 分鐘
（算出 2.93）。午休本身維持固定，不隨緩衝浮動。
"""
from datetime import datetime

from app.services.leave_hours import calculate_leave_hours, calculate_overtime_hours

SETTINGS = {
    "work_start_time": "09:00",
    "work_end_time": "18:00",
    "lunch_start_time": "12:00",
    "lunch_end_time": "13:00",
    "grace_period_minutes": 10,
}
TZ = "Asia/Taipei"


def taipei(date_time: str) -> datetime:
    return datetime.fromisoformat(f"{date_time}+08:00")


def test_single_workday_full_span():
    # 09:00–18:00 扣 12:00–13:00 午休 = 8 小時（不是 9 小時，見 #11 修法）。
    hours = calculate_leave_hours(taipei("2026-03-06T09:00:00"), taipei("2026-03-06T18:00:00"), SETTINGS, TZ)
    assert hours == 8


def test_single_workday_partial():
    # 13:00–17:00 完全落在午休結束之後，不觸及午休區間，維持 4 小時不受影響。
    hours = calculate_leave_hours(taipei("2026-03-06T13:00:00"), taipei("2026-03-06T17:00:00"), SETTINGS, TZ)
    assert hours == 4


def test_partial_span_overlapping_lunch():
    # 11:00–14:00 跨越午休：[11:00,12:00) 1h + [13:00,14:00) 1h = 2 小時。
    hours = calculate_leave_hours(taipei("2026-03-06T11:00:00"), taipei("2026-03-06T14:00:00"), SETTINGS, TZ)
    assert hours == 2


def test_friday_to_monday_excludes_weekend():
    # 週五、週一各 8 小時（扣午休）= 16 小時。
    hours = calculate_leave_hours(taipei("2026-03-06T09:00:00"), taipei("2026-03-09T18:00:00"), SETTINGS, TZ)
    assert hours == 16


def test_workday_outside_work_hours_only_counts_intersection():
    # v1.6：窗口含 ±10 分鐘緩衝（08:50–18:10），07:00–20:00 完全涵蓋緩衝窗，
    # 故等於 8 小時 + 20 分鐘緩衝 = 8.33（不再是卡死表定時間的 8.00）。
    hours = calculate_leave_hours(taipei("2026-03-06T07:00:00"), taipei("2026-03-06T20:00:00"), SETTINGS, TZ)
    assert hours == 8.33


def test_leave_window_extended_by_grace_buffer():
    """實測回報的 bug：11:56 上班、17:56 下班的人請假 08:56–11:56 應為完整 3.00 小時
    （08:56 落在緩衝後的窗口 08:50–12:00 之內），而非卡死表定 09:00 少算 4 分鐘。"""
    hours = calculate_leave_hours(taipei("2026-03-06T08:56:00"), taipei("2026-03-06T11:56:00"), SETTINGS, TZ)
    assert hours == 3.00


def test_leave_before_grace_buffer_not_counted():
    # 08:40–08:50 完全早於緩衝窗起點（08:50），不計入請假時數。
    hours = calculate_leave_hours(taipei("2026-03-06T08:40:00"), taipei("2026-03-06T08:50:00"), SETTINGS, TZ)
    assert hours == 0


def test_full_day_leave_unaffected_by_grace_buffer():
    # 全天假仍恆為扣午休後的 8 小時，不會因為緩衝窗而多算（緩衝只擴大窗口邊界，
    # 不改變本來就完全落在窗口內的請假時數）。
    hours = calculate_leave_hours(taipei("2026-03-06T09:00:00"), taipei("2026-03-06T18:00:00"), SETTINGS, TZ)
    assert hours == 8


def test_leave_hours_shift_with_non_default_grace():
    """驗證緩衝不寫死：把 grace_period_minutes 改成 20 分鐘，08:40–11:40 請假應為
    完整 3.00 小時（窗口起點隨之推早到 08:40）。"""
    custom = {**SETTINGS, "grace_period_minutes": 20}
    hours = calculate_leave_hours(taipei("2026-03-06T08:40:00"), taipei("2026-03-06T11:40:00"), custom, TZ)
    assert hours == 3.00


def test_pure_weekend_span_is_zero():
    hours = calculate_leave_hours(taipei("2026-03-07T09:00:00"), taipei("2026-03-08T18:00:00"), SETTINGS, TZ)
    assert hours == 0


def test_overtime_does_not_exclude_weekend():
    # 2026-03-07 是週六；區間刻意選在午休之後（13:00–17:00），避免與 v1.6 新增的
    # 午休扣除規則混在一起，單純驗證「加班時數計算不排除週末」這件事。
    hours = calculate_overtime_hours(taipei("2026-03-07T13:00:00"), taipei("2026-03-07T17:00:00"), SETTINGS, TZ)
    assert hours == 4


def test_overtime_deducts_lunch_overlap():
    """v1.6 新增：假日出勤橫跨表定午休的加班申請，午休時段不應計入加班時數
    ——09:00–13:00 扣除 12:00–13:00 的午休重疊，剩 3 小時。"""
    hours = calculate_overtime_hours(taipei("2026-03-07T09:00:00"), taipei("2026-03-07T13:00:00"), SETTINGS, TZ)
    assert hours == 3


def test_overtime_deducts_full_lunch_when_spanning_it():
    """08:56–20:56 完整橫跨午休一小時，扣除後應為 11 小時（捨去到 30 分鐘不影響整數）。"""
    hours = calculate_overtime_hours(taipei("2026-03-07T08:56:00"), taipei("2026-03-07T20:56:00"), SETTINGS, TZ)
    assert hours == 11


def test_holiday_dates_excluded():
    holiday_dates = {"2026-05-01"}
    hours = calculate_leave_hours(
        taipei("2026-05-01T09:00:00"), taipei("2026-05-01T18:00:00"), SETTINGS, TZ, holiday_dates
    )
    assert hours == 0


def test_span_excludes_weekend_and_holiday():
    holiday_dates = {"2026-05-01"}
    hours = calculate_leave_hours(
        taipei("2026-04-30T09:00:00"), taipei("2026-05-04T18:00:00"), SETTINGS, TZ, holiday_dates
    )
    assert hours == 16


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_weekend_only_request_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-03-07T09:00:00+08:00",
            "end_time": "2026-03-08T18:00:00+08:00",
            "reason": "個人事務",
        },
    )
    assert res.status_code == 400


async def test_end_before_start_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-03-06T18:00:00+08:00",
            "end_time": "2026-03-06T09:00:00+08:00",
            "reason": "個人事務",
        },
    )
    assert res.status_code == 400


async def test_invalid_leave_type_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "leave_type": "不存在的假別",
            "start_time": "2026-03-06T09:00:00+08:00",
            "end_time": "2026-03-06T18:00:00+08:00",
            "reason": "個人事務",
        },
    )
    assert res.status_code == 400


async def test_seed_holiday_labor_day_zero_hours_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-05-01T09:00:00+08:00",
            "end_time": "2026-05-01T18:00:00+08:00",
            "reason": "個人事務",
        },
    )
    assert res.status_code == 400


async def test_weekend_spanning_request_created_matches_pure_function(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "leave_type": "特別休假",
            "start_time": "2026-03-06T09:00:00+08:00",
            "end_time": "2026-03-09T18:00:00+08:00",
            "reason": "安排個人行程",
        },
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 16
    assert res.json()["request"]["status"] == "pending"


async def test_special_leave_reason_optional(client):
    """特別休假（年假）reason 非必填，其餘假別仍為必填。"""
    token = await _login(client, "employee@demo.com", "Employee123!")

    special_leave_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "leave_type": "特別休假",
            "start_time": "2026-09-10T09:00:00+08:00",
            "end_time": "2026-09-10T18:00:00+08:00",
            "reason": "",
        },
    )
    assert special_leave_res.status_code == 201
    assert special_leave_res.json()["request"]["reason"] == ""

    personal_leave_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-09-11T09:00:00+08:00",
            "end_time": "2026-09-11T18:00:00+08:00",
            "reason": "",
        },
    )
    assert personal_leave_res.status_code == 400
