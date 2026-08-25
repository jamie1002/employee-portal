"""v1.4 需求五.4：出勤與已核准請假交互影響的端對端測試（HTTP 層）。"""
from datetime import datetime, timezone

from app.services import attendance_effective
from app.utils.clock import set_virtual_now
from app.utils.pg_types import pg_date

PUNCH_DATE = "2026-08-25"  # 週二，展示視窗內


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def _approve_leave(client, employee_token, manager_token, start_time, end_time, leave_type="事假"):
    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={"leave_type": leave_type, "start_time": start_time, "end_time": end_time, "reason": "測試"},
    )
    assert create_res.status_code == 201
    request_id = create_res.json()["request"]["id"]

    review_res = await client.patch(
        f"/leave-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )
    assert review_res.status_code == 200
    return request_id


async def test_morning_leave_then_afternoon_punch_is_normal_with_five_hours(client, db):
    """上午請假 3 小時（09:00–12:00，已核准）、13:06 上班、18:06 下班：
    狀態應為 normal，工時應為 5 小時，且不應被判為早退。
    """
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(PUNCH_DATE))

    await _approve_leave(
        client, employee_token, manager_token,
        f"{PUNCH_DATE}T09:00:00+08:00", f"{PUNCH_DATE}T12:00:00+08:00",
    )

    await set_virtual_now(datetime(2026, 8, 25, 5, 6, tzinfo=timezone.utc))  # 台北 13:06:00
    punch_in_res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {employee_token}"})
    assert punch_in_res.status_code == 201
    assert punch_in_res.json()["attendance"]["status"] == "normal"

    await set_virtual_now(datetime(2026, 8, 25, 10, 6, tzinfo=timezone.utc))  # 台北 18:06:00
    punch_out_res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {employee_token}"})
    assert punch_out_res.status_code == 200
    attendance = punch_out_res.json()["attendance"]
    assert attendance["work_hours"] == "5.00"
    assert attendance["is_early_leave"] is False


async def test_early_leave_flagged_when_punch_out_well_before_normal_end(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(PUNCH_DATE))

    await set_virtual_now(datetime(2026, 8, 25, 1, 0, tzinfo=timezone.utc))  # 台北 09:00:00
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {employee_token}"})

    await set_virtual_now(datetime(2026, 8, 25, 8, 0, tzinfo=timezone.utc))  # 台北 16:00:00（提早 2 小時下班）
    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {employee_token}"})
    assert res.json()["attendance"]["is_early_leave"] is True


async def test_pending_punch_recalculated_to_normal_after_half_day_leave_approved(client, db):
    """需求五.4 的完整閉環：員工先打卡被判遲到，事後補請上午假並核准，
    生效狀態應重新計算為 normal（不是永遠卡在 late）。

    v1.5：這個閉環完全在讀取端達成——原始出勤列的 status 永遠停留在打卡當下的
    'late'（那確實是當時發生的事實，見 README「出勤資料純衍生」技術決策），
    生效狀態改由 attendance_effective.resolve_one() 讀取時依最新的已核准請假
    重新判定。
    """
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(PUNCH_DATE))

    await set_virtual_now(datetime(2026, 8, 25, 1, 25, tzinfo=timezone.utc))  # 台北 09:25:00
    punch_in_res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {employee_token}"})
    assert punch_in_res.json()["attendance"]["status"] == "late"

    await _approve_leave(
        client, employee_token, manager_token,
        f"{PUNCH_DATE}T09:00:00+08:00", f"{PUNCH_DATE}T12:00:00+08:00",
    )

    raw = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(PUNCH_DATE)
    )
    assert raw["status"] == "late"  # 原始事實不變

    resolved = await attendance_effective.resolve_one(3, PUNCH_DATE)
    assert resolved["effective_status"] == "normal"


async def test_no_leave_behaviour_unchanged(client, db):
    """回歸保護：沒有任何請假時，判定行為應與 v1.3 完全一致。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(PUNCH_DATE))

    await set_virtual_now(datetime(2026, 8, 25, 1, 5, tzinfo=timezone.utc))  # 台北 09:05:00
    punch_in_res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {employee_token}"})
    assert punch_in_res.json()["attendance"]["status"] == "normal"

    await set_virtual_now(datetime(2026, 8, 25, 10, 10, tzinfo=timezone.utc))  # 台北 18:10:00
    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {employee_token}"})
    assert res.json()["attendance"]["work_hours"] == "8.00"
    assert res.json()["attendance"]["is_early_leave"] is False
