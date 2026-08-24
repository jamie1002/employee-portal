"""≒ Node 版 holiday.test.js。"""


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_list_visible_to_any_role(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/holidays", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["holidays"]) == 15
    assert any(h["holiday_date"] == "2026-05-01" and h["name"] == "勞動節" for h in res.json()["holidays"])


async def test_list_requires_auth(client):
    res = await client.get("/holidays")
    assert res.status_code == 401


async def test_admin_create_holiday(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/holidays", headers={"Authorization": f"Bearer {token}"}, json={"holiday_date": "2027-01-01", "name": "元旦（2027）"}
    )
    assert res.status_code == 201
    assert res.json()["holiday"]["holiday_date"] == "2027-01-01"


async def test_duplicate_date_returns_409(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post(
        "/holidays", headers={"Authorization": f"Bearer {token}"}, json={"holiday_date": "2026-05-01", "name": "重複的勞動節"}
    )
    assert res.status_code == 409


async def test_employee_create_forbidden(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/holidays", headers={"Authorization": f"Bearer {token}"}, json={"holiday_date": "2027-01-01", "name": "元旦（2027）"}
    )
    assert res.status_code == 403


async def test_admin_delete_holiday(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.delete("/holidays/2026-05-01", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 204

    list_res = await client.get("/holidays", headers={"Authorization": f"Bearer {token}"})
    assert not any(h["holiday_date"] == "2026-05-01" for h in list_res.json()["holidays"])


async def test_delete_nonexistent_returns_404(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.delete("/holidays/2099-12-31", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 404


async def test_employee_delete_forbidden(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.delete("/holidays/2026-05-01", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403
