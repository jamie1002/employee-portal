"""≒ Node 版 overtimeRequest.test.js。"""


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_create_success(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T20:00:00+08:00", "reason": "專案上線前準備"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 2
    assert res.json()["request"]["status"] == "pending"


async def test_hours_not_excluded_on_weekend(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T09:00:00+08:00", "end_time": "2026-01-10T13:00:00+08:00", "reason": "假日支援上線"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 4


async def test_end_before_start_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T20:00:00+08:00", "end_time": "2026-01-10T18:00:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 400


async def test_start_not_half_hour_aligned_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:15:00+08:00", "end_time": "2026-01-10T20:00:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 400


async def test_end_not_half_hour_aligned_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T20:45:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 400


async def test_half_hour_boundary_ok(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:30:00+08:00", "end_time": "2026-01-10T20:30:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 2


async def test_missing_reason_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T20:00:00+08:00"},
    )
    assert res.status_code == 400
