"""批次二 #12：請假核准後比照補打卡 UPSERT 反映在出勤紀錄。"""
from unittest.mock import AsyncMock, patch

from app.repositories import attendance as attendance_repository
from app.utils.pg_types import pg_date


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_full_day_leave_approval_creates_on_leave_attendance(client, db):
    """整天請假核准後，涵蓋的每個工作日都寫入 status='on_leave' 的出勤紀錄。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    # 2026-07-06（週一）~ 2026-07-07（週二），兩個完整工作日，皆無既有出勤紀錄。
    for d in ("2026-07-06", "2026-07-07"):
        await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d))

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "特別休假",
            "start_time": "2026-07-06T09:00:00+08:00",
            "end_time": "2026-07-07T18:00:00+08:00",
            "reason": "整天請假測試",
        },
    )
    assert create_res.status_code == 201
    request_id = create_res.json()["request"]["id"]

    review_res = await client.patch(
        f"/leave-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )
    assert review_res.status_code == 200

    for d in ("2026-07-06", "2026-07-07"):
        row = await db.fetchrow(
            "SELECT status, work_hours, punch_in_time, punch_out_time FROM attendances "
            "WHERE user_id = 3 AND punch_date = $1",
            pg_date(d),
        )
        assert row is not None, d
        assert row["status"] == "on_leave"
        assert row["work_hours"] == "8.00"
        assert row["punch_in_time"] is None
        assert row["punch_out_time"] is None


async def test_weekend_not_written_even_if_within_range(client, db):
    """跨週末的請假核准：週六日不應寫入出勤紀錄。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    # 2026-07-10（週五）~ 2026-07-13（週一）。
    for d in ("2026-07-10", "2026-07-11", "2026-07-12", "2026-07-13"):
        await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d))

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-07-10T09:00:00+08:00",
            "end_time": "2026-07-13T18:00:00+08:00",
            "reason": "跨週末測試",
        },
    )
    assert create_res.status_code == 201
    request_id = create_res.json()["request"]["id"]

    await client.patch(
        f"/leave-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )

    for d in ("2026-07-10", "2026-07-13"):
        row = await db.fetchrow(
            "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d)
        )
        assert row is not None and row["status"] == "on_leave", d

    for d in ("2026-07-11", "2026-07-12"):
        row = await db.fetchrow(
            "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d)
        )
        assert row is None, d


async def test_partial_day_leave_does_not_touch_attendance(client, db):
    """半天假（部分時段）核准後不觸碰當天既有出勤紀錄。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    target_date = pg_date("2026-07-14")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date)
    await db.execute(
        "INSERT INTO attendances (user_id, punch_date, status) VALUES (3, $1, 'normal')", target_date
    )

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-07-14T09:00:00+08:00",
            "end_time": "2026-07-14T13:00:00+08:00",
            "reason": "半天假測試",
        },
    )
    assert create_res.status_code == 201
    request_id = create_res.json()["request"]["id"]

    await client.patch(
        f"/leave-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )

    row = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date
    )
    assert row["status"] == "normal"


async def test_rollback_on_attendance_write_failure(client, db):
    """交易回滾：出勤寫入中途失敗 → 申請單狀態仍為 pending，已寫入的那一天也應回滾。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    for d in ("2026-07-20", "2026-07-21"):
        await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d))

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "特別休假",
            "start_time": "2026-07-20T09:00:00+08:00",
            "end_time": "2026-07-21T18:00:00+08:00",
            "reason": "回滾測試",
        },
    )
    request_id = create_res.json()["request"]["id"]

    with patch.object(
        attendance_repository, "upsert_attendance", new=AsyncMock(side_effect=RuntimeError("模擬出勤寫入失敗"))
    ):
        review_res = await client.patch(
            f"/leave-requests/{request_id}/review",
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "approve"},
        )
    assert review_res.status_code == 500

    status_row = await db.fetchrow("SELECT status FROM leave_requests WHERE id = $1", request_id)
    assert status_row["status"] == "pending"

    for d in ("2026-07-20", "2026-07-21"):
        row = await db.fetchrow(
            "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d)
        )
        assert row is None, d
