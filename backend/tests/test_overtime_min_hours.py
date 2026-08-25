"""批次二 #15 / v1.5：加班最短時數門檻（0.5 小時）。

v1.5 起時數改以 30 分鐘為單位無條件捨去（見 leave_hours.calculate_overtime_hours()），
「不足 0.5 小時」的檢查也隨之從 schema 層搬到 service 層（捨去後為 0 才擋），
不再有輸入端的整點／半點對齊限制。
"""


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_half_hour_boundary_returns_201(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T18:30:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 0.5


async def test_below_half_hour_rejected_with_dedicated_code(client):
    """12 分鐘捨去到 30 分鐘單位後為 0 小時，須擋下，不能顯示成 0 小時的申請。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T18:12:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "OVERTIME_TOO_SHORT"
