"""≒ Node 版 leaveRequest.hours.test.js（v1.3 批次二 #11 更新為扣除午休後的期望值）。
SPEC §9.3 必測邊界：請假時數跨週末排除。
"""
from datetime import datetime

from app.services.leave_hours import calculate_leave_hours, calculate_overtime_hours

SETTINGS = {"work_start_time": "09:00", "work_end_time": "18:00", "lunch_start_time": "12:00", "lunch_end_time": "13:00"}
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
    hours = calculate_leave_hours(taipei("2026-03-06T07:00:00"), taipei("2026-03-06T20:00:00"), SETTINGS, TZ)
    assert hours == 8


def test_pure_weekend_span_is_zero():
    hours = calculate_leave_hours(taipei("2026-03-07T09:00:00"), taipei("2026-03-08T18:00:00"), SETTINGS, TZ)
    assert hours == 0


def test_overtime_does_not_exclude_weekend():
    hours = calculate_overtime_hours(taipei("2026-03-07T09:00:00"), taipei("2026-03-07T13:00:00"))
    assert hours == 4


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
