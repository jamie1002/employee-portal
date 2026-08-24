"""≒ Node 版 attendance.punchIn.test.js。"""
import asyncio
from datetime import datetime, timezone

from app.config.settings import settings
from app.utils.clock import get_virtual_now, set_virtual_now
from app.utils.datetime_utils import get_business_date
from app.utils.pg_types import pg_date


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

    success = first if first.status_code == 201 else second
    punch_date = success.json()["attendance"]["punch_date"]
    count = await db.fetchrow(
        "SELECT COUNT(*)::int AS count FROM attendances WHERE user_id = 3 AND punch_date = $1",
        pg_date(punch_date),
    )
    assert count["count"] == 1


def test_utc_2330_maps_to_next_day_taipei():
    # 打卡時間戳一律經 get_virtual_now()（見批次三 #19），HTTP 層已無法再用 freeze_time
    # 模擬任意真實時刻；UTC↔台北的跨日換算邏輯本身是與「now 從哪裡來」無關的純函式，
    # 故直接測 get_business_date()，與先前透過 HTTP 打卡驗證的邏輯完全等價。
    moment = datetime(2026, 3, 4, 23, 30, tzinfo=timezone.utc)
    assert get_business_date(moment, tz="Asia/Taipei") == "2026-03-05"


def test_utc_1530_maps_to_same_day_taipei():
    moment = datetime(2026, 3, 4, 15, 30, tzinfo=timezone.utc)
    assert get_business_date(moment, tz="Asia/Taipei") == "2026-03-04"


async def test_weekend_punch_holiday_work_status(client):
    # 展示虛擬時鐘只能撥到 2026-08-24~08-31 之間；該週六（08-29）恰可驗證假日出勤邏輯。
    await set_virtual_now(datetime(2026, 8, 29, 1, 0, tzinfo=timezone.utc))  # 台北 2026-08-29 09:00，週六
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 201
    assert res.json()["attendance"]["status"] == "holiday_work"
    assert res.json()["attendance"]["is_workday"] is False


async def test_seed_holiday_labor_day_holiday_work_status(client, db):
    # 種子資料的國定假日（如 5/1 勞動節）都落在展示視窗（2026-08-24~08-31）之外，
    # 故在此臨時插入一筆落在視窗內的假日紀錄，驗證「查表判定假日」邏輯本身，
    # 與先前用種子勞動節資料驗證的是同一段程式碼、同一種驗證方式。
    await db.execute(
        "INSERT INTO holidays (holiday_date, name) VALUES ($1, '測試用展示視窗內假日') ON CONFLICT DO NOTHING",
        pg_date("2026-08-26"),
    )
    await set_virtual_now(datetime(2026, 8, 26, 1, 0, tzinfo=timezone.utc))  # 台北 2026-08-26 09:00
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 201
    assert res.json()["attendance"]["status"] == "holiday_work"
    assert res.json()["attendance"]["is_workday"] is False


async def test_weekday_is_workday_true(client):
    await set_virtual_now(datetime(2026, 8, 26, 1, 0, tzinfo=timezone.utc))  # 台北 2026-08-26 09:00，週三
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.json()["attendance"]["is_workday"] is True


async def test_punch_date_matches_taipei_today(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    expected = get_business_date(await get_virtual_now(), tz=settings.APP_TIMEZONE)
    assert res.json()["attendance"]["punch_date"] == expected
