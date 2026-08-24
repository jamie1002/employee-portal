"""≒ Node 版 attendance.punchOut.test.js。"""
from datetime import datetime, timezone

from app.utils.clock import set_virtual_now


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_normal_punch_out_records_work_hours(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["attendance"]["punch_out_time"]
    assert res.json()["attendance"]["work_hours"] is not None


async def test_punch_out_without_punch_in_returns_400(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 400


async def test_duplicate_punch_out_returns_409(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})

    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 409


async def test_work_hours_capped_at_8_when_09_to_1830(client):
    # 打卡時間戳一律經 get_virtual_now()（見批次三 #19），改用 set_virtual_now() 撥動展示
    # 虛擬時鐘，取代原本的 freeze_time；日期固定在 2026-08-24（週一，展示視窗內的工作日）。
    await set_virtual_now(datetime(2026, 8, 24, 1, 0, tzinfo=timezone.utc))  # 台北 09:00:00
    token = await _login(client, "employee@demo.com", "Employee123!")
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    await set_virtual_now(datetime(2026, 8, 24, 10, 30, tzinfo=timezone.utc))  # 台北 18:30:00
    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})

    assert res.json()["attendance"]["work_hours"] == "8.00"


async def test_flex_work_hours_09_10_start(client):
    await set_virtual_now(datetime(2026, 8, 24, 1, 10, tzinfo=timezone.utc))  # 台北 09:10:00
    token = await _login(client, "employee@demo.com", "Employee123!")
    punch_in_res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert punch_in_res.json()["attendance"]["status"] == "normal"

    await set_virtual_now(datetime(2026, 8, 24, 10, 20, tzinfo=timezone.utc))  # 台北 18:20:00
    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})

    # 09:10 + 8 小時（扣午休）= 18:10 為正常工時結束；work_hours 封頂 8 小時；
    # 加班需從 18:10 + 30 分鐘 = 18:40 才起算。
    # set_virtual_now() 設定的是「設定當下」那一刻，punch_in_time 實際落在呼叫 API 當下
    # （比設定時間晚了幾十毫秒的真實流逝時間），故此處允許極小誤差而非要求完全相等。
    from datetime import datetime as dt

    assert res.json()["attendance"]["work_hours"] == "8.00"
    actual = dt.fromisoformat(res.json()["attendance"]["overtime_eligible_start"].replace("Z", "+00:00"))
    expected = dt.fromisoformat("2026-08-24T10:40:00+00:00")
    assert abs((actual - expected).total_seconds()) < 1


async def test_early_leave_reflects_actual_hours(client):
    await set_virtual_now(datetime(2026, 8, 24, 1, 0, tzinfo=timezone.utc))  # 台北 09:00:00
    token = await _login(client, "employee@demo.com", "Employee123!")
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    await set_virtual_now(datetime(2026, 8, 24, 7, 0, tzinfo=timezone.utc))  # 台北 15:00:00
    res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})

    # 09:00–15:00 共 6 小時，扣掉午休 1 小時 = 5 小時。
    assert res.json()["attendance"]["work_hours"] == "5.00"
