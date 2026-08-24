"""快速涵蓋各主要端點是否至少能正常回應，細節驗證留給各專屬測試檔。"""


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["token"]


async def test_login_and_me(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["user"]["role"] == "admin"


async def test_attendance_today(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/attendance/today", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert "is_workday" in res.json()["attendance"]


async def test_users_list_visible_to_employee(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/users", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["users"]) > 0


async def test_holidays_list(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/holidays", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["holidays"]) > 0


async def test_leave_quota(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/leave-quota/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    types = {q["leave_type"] for q in res.json()["quota"]}
    assert types == {"特別休假", "事假", "病假", "公假"}


async def test_rooms_list(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/rooms", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["rooms"]) == 4


async def test_settings_get(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/settings", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["settings"]["work_start_time"] == "09:00:00"
