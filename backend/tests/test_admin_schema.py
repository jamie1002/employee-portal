"""批次三 #17：DB Schema 視覺化頁面。"""
from app.config.business_tables import BUSINESS_TABLES


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_admin_can_view_schema(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/admin/schema", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    tables = res.json()["tables"]
    assert set(tables.keys()) == set(BUSINESS_TABLES)


async def test_users_table_has_expected_columns_and_keys(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/admin/schema", headers={"Authorization": f"Bearer {token}"})
    users_columns = {c["name"]: c for c in res.json()["tables"]["users"]}

    assert users_columns["id"]["is_primary_key"] is True
    assert users_columns["department_id"]["is_foreign_key"] is True
    assert users_columns["department_id"]["references"] == {"table": "departments", "column": "id"}
    assert users_columns["email"]["nullable"] is False


async def test_demo_clock_not_exposed(client):
    """demo_clock 為內部物件，不應出現在白名單內。"""
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/admin/schema", headers={"Authorization": f"Bearer {token}"})
    assert "demo_clock" not in res.json()["tables"]


async def test_non_admin_forbidden(client):
    manager_token = await _login(client, "manager@demo.com", "Manager123!")
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    manager_res = await client.get("/admin/schema", headers={"Authorization": f"Bearer {manager_token}"})
    employee_res = await client.get("/admin/schema", headers={"Authorization": f"Bearer {employee_token}"})

    assert manager_res.status_code == 403
    assert employee_res.status_code == 403


# ------------------------------------------------------------------------
# v1.4 需求六.1：資料內容預覽 GET /admin/schema/{table}/rows
# ------------------------------------------------------------------------

async def test_admin_can_preview_table_rows(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/admin/schema/departments/rows", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert "id" in body["columns"]
    assert len(body["rows"]) <= 20
    assert len(body["rows"]) > 0


async def test_preview_rejects_table_outside_allowlist(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/admin/schema/demo_clock/rows", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 400

    # 不存在的表名／嘗試夾帶 SQL 也必須被同一道白名單擋下，不得引發 500。
    res = await client.get(
        "/admin/schema/users%3B%20DROP%20TABLE%20users--/rows", headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 400


async def test_preview_masks_password_hash(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/admin/schema/users/rows", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    password_index = body["columns"].index("password_hash")
    assert all(row[password_index] == "******" for row in body["rows"])


async def test_preview_non_admin_forbidden(client):
    manager_token = await _login(client, "manager@demo.com", "Manager123!")
    res = await client.get("/admin/schema/users/rows", headers={"Authorization": f"Bearer {manager_token}"})
    assert res.status_code == 403
