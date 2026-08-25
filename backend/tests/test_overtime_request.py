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
    # 區間刻意選在午休之後（13:00–17:00），避免與 v1.6 新增的午休扣除規則混在一起。
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T13:00:00+08:00", "end_time": "2026-01-10T17:00:00+08:00", "reason": "假日支援上線"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 4


async def test_hours_deduct_lunch_overlap_across_workday_lunch(client):
    """v1.6 新增：假日出勤橫跨表定午休的加班申請，午休時段不應計入加班時數
    ——09:00–13:00 扣除 12:00–13:00 的午休重疊，剩 3 小時。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T09:00:00+08:00", "end_time": "2026-01-10T13:00:00+08:00", "reason": "假日支援上線"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 3


async def test_end_before_start_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T20:00:00+08:00", "end_time": "2026-01-10T18:00:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 400


async def test_start_not_half_hour_aligned_hours_floored(client):
    """v1.5：不再鎖死起訖時間須對齊整點／半點——18:15~20:00 共 1h45m，
    以 30 分鐘為單位捨去為 1.5 小時，應成功送出。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:15:00+08:00", "end_time": "2026-01-10T20:00:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 1.5


async def test_end_not_half_hour_aligned_hours_floored(client):
    """18:00~20:45 共 2h45m，以 30 分鐘為單位捨去為 2.5 小時。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T20:45:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 2.5


async def test_user_reported_example_18_40_to_21_10_is_2_5_hours(client):
    """使用者實測回報的情境：18:40 加班到 21:10，應為完整 2.5 小時
    （v1.4 鎖死整點／半點對齊會直接擋下這筆真實加班區間）。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:40:00+08:00", "end_time": "2026-01-10T21:10:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 2.5


async def test_less_than_30_minutes_after_flooring_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T18:29:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "OVERTIME_TOO_SHORT"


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
