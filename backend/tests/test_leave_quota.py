"""≒ Node 版 leaveQuota.test.js。"""
import pytest

from app.services.leave_quota import current_special_leave_period, special_leave_days

TABLE_CASES = [
    (0, 0), (3, 0), (5, 0), (6, 3), (11, 3), (12, 7), (23, 7), (24, 10), (35, 10),
    (36, 14), (59, 14), (60, 15), (119, 15), (120, 15), (132, 16), (300, 30), (360, 30),
]


@pytest.mark.parametrize("months,expected_days", TABLE_CASES)
def test_special_leave_days_table(months, expected_days):
    assert special_leave_days(months) == expected_days


def test_period_before_6_months():
    period = current_special_leave_period("2026-06-01", "2026-08-24")
    assert period["days"] == 0
    assert period["period_start"] == {"year": 2026, "month": 6, "day": 1}
    assert period["period_end"] == {"year": 2026, "month": 12, "day": 1}


def test_period_6_to_12_months():
    period = current_special_leave_period("2025-06-01", "2026-01-15")
    assert period["days"] == 3


def test_period_exactly_3_years():
    period = current_special_leave_period("2023-01-10", "2026-02-01")
    assert period["days"] == 14
    assert period["period_start"] == {"year": 2026, "month": 1, "day": 10}
    assert period["period_end"] == {"year": 2027, "month": 1, "day": 10}


def test_period_end_of_month_hire_date_clamped():
    period = current_special_leave_period("2025-01-31", "2025-03-15")
    assert period["period_end"] == {"year": 2025, "month": 7, "day": 31}


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_requires_auth(client):
    res = await client.get("/leave-quota/me")
    assert res.status_code == 401


async def test_four_types_with_hours_converted(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/leave-quota/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    quota = {q["leave_type"]: q for q in res.json()["quota"]}
    assert len(res.json()["quota"]) == 4
    assert quota["特別休假"]["quota_hours"] == 56
    assert quota["事假"]["quota_hours"] == 112
    assert quota["病假"]["quota_hours"] == 240
    assert quota["公假"]["quota_hours"] is None
    assert quota["公假"]["remaining_hours"] is None


async def test_admin_special_leave_quota(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/leave-quota/me", headers={"Authorization": f"Bearer {token}"})
    special = next(q for q in res.json()["quota"] if q["leave_type"] == "特別休假")
    assert special["quota_hours"] == 120


async def test_approved_counts_pending_and_rejected_do_not(client):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "事假", "start_time": "2026-03-09T09:00:00+08:00",
            "end_time": "2026-03-09T13:00:00+08:00", "reason": "個人事務",
        },
    )
    assert create_res.status_code == 201

    before = await client.get("/leave-quota/me", headers={"Authorization": f"Bearer {employee_token}"})
    personal_before = next(q for q in before.json()["quota"] if q["leave_type"] == "事假")
    assert personal_before["used_hours"] == 0

    await client.patch(
        f"/leave-requests/{create_res.json()['request']['id']}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )

    after = await client.get("/leave-quota/me", headers={"Authorization": f"Bearer {employee_token}"})
    personal_after = next(q for q in after.json()["quota"] if q["leave_type"] == "事假")
    # 09:00–13:00 扣掉 12:00–13:00 午休 = 3 小時（見批次二 #11：請假時數扣除午休）。
    assert personal_after["used_hours"] == 3
    assert personal_after["remaining_hours"] == 109
