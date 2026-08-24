"""批次三 #21：匯出模組。"""
import openpyxl
import io


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_column_selection_returns_only_selected_columns(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/employees",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["name", "email"]},
    )
    assert res.status_code == 200
    data = res.json()
    assert [c["key"] for c in data["columns"]] == ["name", "email"]
    assert all(len(row) == 2 for row in data["rows"])


async def test_employees_export_includes_employee_no_by_default(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post("/exports/employees", headers={"Authorization": f"Bearer {token}"}, json={})
    assert res.status_code == 200
    keys = [c["key"] for c in res.json()["columns"]]
    assert "employee_no" in keys


async def test_manager_department_scope_forced_ignores_client_filter(client):
    """manager 傳入別部門的 department_id 也會被後端覆蓋成自己的部門（見批次三 #21 明確要求）。"""
    token = await _login(client, "manager@demo.com", "Manager123!")  # 部門主管，department_id=1
    res = await client.post(
        "/exports/employees",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"department_id": 2}, "columns": ["name", "department_name"]},
    )
    assert res.status_code == 200
    rows = res.json()["rows"]
    assert len(rows) > 0
    assert all(row[1] == "資訊部" for row in rows)


async def test_employee_export_returns_403(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/exports/employees", headers={"Authorization": f"Bearer {token}"}, json={})
    assert res.status_code == 403


async def test_attendance_export_date_range_filter(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/attendance",
        headers={"Authorization": f"Bearer {token}"},
        json={"filters": {"start_date": "2026-08-01", "end_date": "2026-08-23"}, "columns": ["punch_date"]},
    )
    assert res.status_code == 200
    for row in res.json()["rows"]:
        assert "2026-08-01" <= row[0] <= "2026-08-23"


async def test_invalid_column_rejected(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/employees",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["password_hash"]},
    )
    assert res.status_code == 400


async def test_unknown_kind_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post("/exports/not-a-real-kind", headers={"Authorization": f"Bearer {token}"}, json={})
    assert res.status_code == 400


async def test_xlsx_download_readable_by_openpyxl(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/employees?format=xlsx",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["employee_no", "name"]},
    )
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "attachment" in res.headers["content-disposition"]

    workbook = openpyxl.load_workbook(io.BytesIO(res.content))
    sheet = workbook.active
    header = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert header == ["員工編號", "姓名"]
    assert sheet.max_row >= 2  # 至少一筆資料列 + 表頭


async def test_room_bookings_export(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/exports/room-bookings",
        headers={"Authorization": f"Bearer {token}"},
        json={"columns": ["room_name", "booked_by_name", "status"]},
    )
    assert res.status_code == 200
    assert [c["key"] for c in res.json()["columns"]] == ["room_name", "booked_by_name", "status"]
