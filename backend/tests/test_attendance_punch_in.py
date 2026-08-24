"""≒ Node 版 attendance.punchIn.test.js。"""
import asyncio

from freezegun import freeze_time


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_first_punch_in_creates_record(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 201
    assert res.json()["attendance"]["punch_in_time"]
    assert res.json()["attendance"]["status"] in ("normal", "late")


async def test_duplicate_punch_in_returns_409_original_preserved(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    first = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    first_punch_in_time = first.json()["attendance"]["punch_in_time"]

    second = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert second.status_code == 409

    from datetime import datetime

    check = await db.fetchrow("SELECT punch_in_time FROM attendances WHERE user_id = 3 ORDER BY id DESC LIMIT 1")
    expected = datetime.fromisoformat(first_punch_in_time.replace("Z", "+00:00"))
    # JSON 回應僅到毫秒精度，DB 內為微秒精度，比對前先截到毫秒。
    actual_ms = check["punch_in_time"].replace(microsecond=(check["punch_in_time"].microsecond // 1000) * 1000)
    assert actual_ms == expected


async def test_no_token_returns_401(client):
    res = await client.post("/attendance/punch-in")
    assert res.status_code == 401


async def test_smuggled_user_id_ignored(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"}, json={"user_id": 1})
    assert res.status_code == 201
    check = await db.fetchrow("SELECT user_id FROM attendances WHERE id = $1", res.json()["attendance"]["id"])
    assert check["user_id"] == 3


async def test_concurrent_punch_in_exactly_one_succeeds(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")

    async def submit():
        return await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    first, second = await asyncio.gather(submit(), submit())
    statuses = sorted([first.status_code, second.status_code])
    assert statuses == [201, 409]

    count = await db.fetchrow(
        "SELECT COUNT(*)::int AS count FROM attendances "
        "WHERE user_id = 3 AND punch_date = (now() AT TIME ZONE 'Asia/Taipei')::date"
    )
    assert count["count"] == 1


async def test_utc_2330_maps_to_next_day_taipei(client):
    with freeze_time("2026-03-04T23:30:00+00:00"):
        token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.json()["attendance"]["punch_date"] == "2026-03-05"


async def test_utc_1530_maps_to_same_day_taipei(client):
    with freeze_time("2026-03-04T15:30:00+00:00"):
        token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.json()["attendance"]["punch_date"] == "2026-03-04"


async def test_weekend_punch_holiday_work_status(client):
    with freeze_time("2026-03-07T01:00:00+00:00"):  # 台北 2026-03-07 09:00，週六
        token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 201
    assert res.json()["attendance"]["status"] == "holiday_work"
    assert res.json()["attendance"]["is_workday"] is False


async def test_seed_holiday_labor_day_holiday_work_status(client):
    with freeze_time("2026-05-01T01:00:00+00:00"):
        token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 201
    assert res.json()["attendance"]["status"] == "holiday_work"
    assert res.json()["attendance"]["is_workday"] is False


async def test_weekday_is_workday_true(client):
    with freeze_time("2026-03-04T01:00:00+00:00"):  # 台北 2026-03-04 09:00，週三
        token = await _login(client, "employee@demo.com", "Employee123!")
        res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.json()["attendance"]["is_workday"] is True


async def test_punch_date_matches_taipei_today(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    expected = await db.fetchrow("SELECT to_char((now() AT TIME ZONE 'Asia/Taipei')::date, 'YYYY-MM-DD') AS today")
    assert res.json()["attendance"]["punch_date"] == expected["today"]
