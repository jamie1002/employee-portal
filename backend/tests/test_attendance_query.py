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


async def test_my_records_status_filter_normal_excludes_missing_punch_out(client, db):
    """v1.6 修正：篩「正常」不該連未打下班卡的日子也篩出——這些日子的
    effective_status 雖仍是 normal，但同時該顯示「未打下班卡」徽章，篩選結果
    不該宣稱它是正常（實測回報：從狀態列篩選正常，會篩出未打下班卡的日子）。
    """
    from datetime import datetime, timezone

    from app.utils.pg_types import pg_date

    target_date = "2026-07-10"
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(target_date))
    await db.execute(
        "INSERT INTO attendances (user_id, punch_date, punch_in_time, status) VALUES (3, $1, $2, 'normal')",
        pg_date(target_date),
        datetime(2026, 7, 10, 1, 0, tzinfo=timezone.utc),
    )

    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/me",
        params={"status": "normal", "start_date": target_date, "end_date": target_date},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    assert res.json()["records"] == []


async def test_my_records_invalid_status_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/me", params={"status": "not-a-real-status"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 400


# ------------------------------------------------------------------------
# v1.6 批 F：has_changes——日期旁的異動申請標記，涵蓋所有狀態（不只已核准）
# ------------------------------------------------------------------------

async def test_has_changes_true_for_day_with_rejected_leave_request(client):
    """8/10：病假被駁回，但當天仍有真實出勤（遲到）——is_adjusted 為假（沒有核准
    改動生效值），但 has_changes 該為真（這天確實有一筆請假申請，只是被駁回）。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/me",
        params={"start_date": "2026-08-10", "end_date": "2026-08-10"},
        headers={"Authorization": f"Bearer {token}"},
    )
    records = res.json()["records"]
    assert len(records) == 1
    assert records[0]["has_changes"] is True
    assert records[0]["is_adjusted"] is False


async def test_has_changes_true_for_day_with_pending_punch_request(client):
    """8/17：忘記打上班卡、中午才補打，員工回頭送出待審核的補打卡申請——
    待審核不影響生效值（is_adjusted 為假），但 has_changes 該為真。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/me",
        params={"start_date": "2026-08-17", "end_date": "2026-08-17"},
        headers={"Authorization": f"Bearer {token}"},
    )
    records = res.json()["records"]
    assert len(records) == 1
    assert records[0]["has_changes"] is True
    assert records[0]["is_adjusted"] is False


async def test_has_changes_false_for_ordinary_day_without_any_request(client, db):
    from datetime import datetime, timezone

    from app.utils.pg_types import pg_date

    target_date = "2026-07-15"
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(target_date))
    await db.execute("DELETE FROM punch_requests WHERE user_id = 3 AND target_date = $1", pg_date(target_date))
    await db.execute(
        "DELETE FROM leave_requests WHERE user_id = 3 AND (start_time::date <= $1 AND end_time::date >= $1)",
        pg_date(target_date),
    )
    await db.execute(
        "INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours) "
        "VALUES (3, $1, $2, $3, 'normal', 8)",
        pg_date(target_date),
        datetime(2026, 7, 15, 1, 0, tzinfo=timezone.utc),
        datetime(2026, 7, 15, 10, 0, tzinfo=timezone.utc),
    )

    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(
        "/attendance/me",
        params={"start_date": target_date, "end_date": target_date},
        headers={"Authorization": f"Bearer {token}"},
    )
    records = res.json()["records"]
    assert len(records) == 1
    assert records[0]["has_changes"] is False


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
