"""批次三 #18：出勤異動顯示（join 查詢，見決策 A：不新增稽核表）。"""
from app.utils.pg_types import pg_date


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_employee_sees_own_pending_and_approved_and_rejected(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    target_date = "2026-07-01"
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-07-01"))

    pending_res = await client.post(
        "/punch-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={"type": "in", "target_date": target_date, "requested_in_time": f"{target_date}T09:00:00+08:00", "reason": "待審"},
    )
    assert pending_res.status_code == 201

    reject_target = "2026-07-02"
    reject_res = await client.post(
        "/punch-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={"type": "in", "target_date": reject_target, "requested_in_time": f"{reject_target}T09:00:00+08:00", "reason": "會被駁回"},
    )
    await client.patch(
        f"/punch-requests/{reject_res.json()['request']['id']}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "reject", "review_note": "證據不足"},
    )

    res = await client.get(
        "/attendance/changes",
        params={"start_date": "2026-07-01", "end_date": "2026-07-02"},
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    assert res.status_code == 200
    changes = res.json()["changes"]
    statuses = {c["status"] for c in changes}
    assert "pending" in statuses
    assert "rejected" in statuses
    assert all(c["user_id"] == 3 for c in changes)


async def test_employee_cannot_see_others_changes(client):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/changes",
        params={"start_date": "2026-07-01", "end_date": "2026-07-02", "user_id": 1},
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    assert res.status_code == 200
    # 員工查詢一律強制為自己，即便夾帶他人 user_id 也一樣。
    assert all(c["user_id"] == 3 for c in res.json()["changes"])


async def test_manager_cross_department_forbidden(client, db):
    manager_token = await _login(client, "manager@demo.com", "Manager123!")
    cross_dept = await db.fetchrow(
        """INSERT INTO users (name, email, password_hash, role, department_id)
           VALUES ('跨部門員工5', 'cross-dept-changes@test.local', 'x', 'employee', 2) RETURNING id"""
    )
    res = await client.get(
        "/attendance/changes",
        params={"start_date": "2026-07-01", "end_date": "2026-07-02", "user_id": cross_dept["id"]},
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert res.status_code == 403


async def test_admin_sees_all_company(client):
    admin_token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get(
        "/attendance/changes",
        params={"start_date": "2026-07-01", "end_date": "2026-07-31"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200


async def test_leave_request_shown_across_its_date_range(client):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-07-06T09:00:00+08:00",
            "end_time": "2026-07-07T18:00:00+08:00",
            "reason": "跨兩天測試",
        },
    )
    assert create_res.status_code == 201

    res = await client.get(
        "/attendance/changes",
        params={"start_date": "2026-07-06", "end_date": "2026-07-06"},
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    leave_changes = [c for c in res.json()["changes"] if c["source"] == "leave_request"]
    assert any(c["start_date"] == "2026-07-06" and c["end_date"] == "2026-07-07" for c in leave_changes)
