"""≒ Node 版 attendance.query.test.js。"""


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_my_records_only_own_sorted_desc(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/attendance/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["records"]) > 0
    assert all(r["user_id"] == 3 for r in res.json()["records"])
    dates = [r["punch_date"] for r in res.json()["records"]]
    assert dates == sorted(dates, reverse=True)


async def test_date_range_and_pagination(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    unpaged = await client.get("/attendance/me", headers={"Authorization": f"Bearer {token}"})
    total_count = unpaged.json()["total"]
    assert total_count > 2

    res = await client.get("/attendance/me", params={"page": 1, "page_size": 2}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["records"]) == 2
    assert res.json()["total"] == total_count

    all_dates = [r["punch_date"] for r in unpaged.json()["records"]]
    last_date = all_dates[-1]
    range_res = await client.get(
        "/attendance/me", params={"start_date": last_date, "end_date": last_date}, headers={"Authorization": f"Bearer {token}"}
    )
    assert len(range_res.json()["records"]) == 1
    assert range_res.json()["records"][0]["punch_date"] == last_date


async def test_query_smuggled_user_id_ignored(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/attendance/me", params={"user_id": 1}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert all(r["user_id"] == 3 for r in res.json()["records"])


async def test_today_no_record_has_punched_in_false(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/attendance/today", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["attendance"]["has_punched_in"] is False
    assert res.json()["attendance"]["has_punched_out"] is False


async def test_company_admin_sees_names(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/attendance", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["records"]) > 0
    assert "user_name" in res.json()["records"][0]
    assert "department_name" in res.json()["records"][0]


async def test_company_filter_by_user_id(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/attendance", params={"user_id": 3}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert all(r["user_id"] == 3 for r in res.json()["records"])


async def test_company_forbidden_for_employee_and_manager(client):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    employee_res = await client.get("/attendance", headers={"Authorization": f"Bearer {employee_token}"})
    manager_res = await client.get("/attendance", headers={"Authorization": f"Bearer {manager_token}"})
    assert employee_res.status_code == 403
    assert manager_res.status_code == 403


# ------------------------------------------------------------------------
# v1.5：狀態篩選比對生效值（見 attendance_effective.py）
# ------------------------------------------------------------------------

async def test_my_records_status_filter_matches_effective_status(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/attendance/me", params={"status": "late"}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["records"]) > 0
    assert all(r["effective_status"] == "late" for r in res.json()["records"])


async def test_my_records_status_filter_missing_punch_out(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/me", params={"status": "missing_punch_out"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 200
    for r in res.json()["records"]:
        assert r["is_missing_punch_out"] is True


async def test_my_records_invalid_status_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/me", params={"status": "not-a-real-status"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 400


async def test_company_records_date_range_and_status_filter(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get(
        "/attendance",
        params={"start_date": "2026-08-01", "end_date": "2026-08-23", "status": "normal"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    for r in res.json()["records"]:
        assert "2026-08-01" <= r["punch_date"] <= "2026-08-23"
        assert r["effective_status"] == "normal"
