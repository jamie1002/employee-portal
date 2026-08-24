"""≒ Node 版 attendance.punchOut.test.js。"""
from freezegun import freeze_time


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
    with freeze_time("2026-03-04T01:00:00+00:00"):  # 台北 09:00:00
        token = await _login(client, "employee@demo.com", "Employee123!")
        await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    with freeze_time("2026-03-04T10:30:00+00:00"):  # 台北 18:30:00，跳躍後 token 已過期需重新登入
        fresh_token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {fresh_token}"})

    assert res.json()["attendance"]["work_hours"] == "8.00"


async def test_flex_work_hours_09_10_start(client):
    with freeze_time("2026-03-04T01:10:00+00:00"):  # 台北 09:10:00
        token = await _login(client, "employee@demo.com", "Employee123!")
        punch_in_res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert punch_in_res.json()["attendance"]["status"] == "normal"

    with freeze_time("2026-03-04T10:20:00+00:00"):  # 台北 18:20:00
        fresh_token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {fresh_token}"})

    # 09:10 + 8 小時（扣午休）= 18:10 為正常工時結束；work_hours 封頂 8 小時；
    # 加班需從 18:10 + 30 分鐘 = 18:40 才起算。
    # 注意：此處用 freeze_time 模擬時間，overtime_eligible_start 是由
    # freezegun 的 FakeDatetime 算出來的，其確切 JSON 字串格式（+00:00 而非 Z）
    # 只在測試環境下如此——正式環境用真正的 datetime.datetime 一律輸出 .000Z
    # （見 test_smoke.py / 手動驗證），故這裡改以時間值本身比對，不比對字串格式。
    from datetime import datetime

    assert res.json()["attendance"]["work_hours"] == "8.00"
    actual = datetime.fromisoformat(res.json()["attendance"]["overtime_eligible_start"].replace("Z", "+00:00"))
    assert actual == datetime.fromisoformat("2026-03-04T10:40:00+00:00")


async def test_early_leave_reflects_actual_hours(client):
    with freeze_time("2026-03-04T01:00:00+00:00"):  # 台北 09:00:00
        token = await _login(client, "employee@demo.com", "Employee123!")
        await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    with freeze_time("2026-03-04T07:00:00+00:00"):  # 台北 15:00:00
        fresh_token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {fresh_token}"})

    # 09:00–15:00 共 6 小時，扣掉午休 1 小時 = 5 小時。
    assert res.json()["attendance"]["work_hours"] == "5.00"
