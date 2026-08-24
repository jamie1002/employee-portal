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
