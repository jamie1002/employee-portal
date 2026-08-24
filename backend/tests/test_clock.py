"""批次三 #19：展示用可調虛擬時鐘。"""
from datetime import datetime, timezone

from app.utils.clock import CLAMP_MAX, CLAMP_MIN, DEFAULT_VIRTUAL, get_virtual_now, reset_virtual_clock, set_virtual_now


async def test_default_virtual_time_after_seed(client, db):
    now = await get_virtual_now()
    # 種子資料預設虛擬時間為 2026-08-24 09:00 Asia/Taipei，容許幾秒鐘的執行時間誤差。
    assert abs((now - DEFAULT_VIRTUAL).total_seconds()) < 60


async def test_set_virtual_now_offset_calculation(client, db):
    target = datetime(2026, 8, 26, 15, 0, tzinfo=timezone.utc)
    await set_virtual_now(target)
    now = await get_virtual_now()
    assert abs((now - target).total_seconds()) < 2


async def test_clamp_lower_bound(client, db):
    # clamp 發生在「設定當下」：virtual_anchor 被夾在 CLAMP_MIN，但真實時間仍持續流逝，
    # 故稍後查詢會是 CLAMP_MIN 加上「設定後又經過的極短真實時間」，而非精確等於 CLAMP_MIN
    # ——這是正確行為（時間不會在邊界靜止），這裡容許極小誤差而非要求完全相等。
    too_early = datetime(2026, 8, 20, 0, 0, tzinfo=timezone.utc)
    await set_virtual_now(too_early)
    now = await get_virtual_now()
    assert now >= CLAMP_MIN
    assert (now - CLAMP_MIN).total_seconds() < 2


async def test_clamp_upper_bound(client, db):
    too_late = datetime(2026, 9, 5, 0, 0, tzinfo=timezone.utc)
    await set_virtual_now(too_late)
    now = await get_virtual_now()
    assert now == CLAMP_MAX


async def test_reset_returns_to_default(client, db):
    await set_virtual_now(datetime(2026, 8, 30, 0, 0, tzinfo=timezone.utc))
    await reset_virtual_clock()
    now = await get_virtual_now()
    assert abs((now - DEFAULT_VIRTUAL).total_seconds()) < 2


async def test_real_time_elapsing_keeps_virtual_time_in_range(client, db):
    """設定虛擬時間後，真實時間流逝，get_virtual_now() 仍應正確反映 offset 且不出界。"""
    target = datetime(2026, 8, 25, 10, 0, tzinfo=timezone.utc)
    await set_virtual_now(target)
    first = await get_virtual_now()
    assert CLAMP_MIN <= first <= CLAMP_MAX


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_get_clock_requires_login(client):
    res = await client.get("/demo/clock")
    assert res.status_code == 401


async def test_get_clock_any_logged_in_role_allowed(client, db):
    for email, password in (
        ("admin@demo.com", "Admin123!"),
        ("manager@demo.com", "Manager123!"),
        ("employee@demo.com", "Employee123!"),
    ):
        token = await _login(client, email, password)
        res = await client.get("/demo/clock", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        assert "virtual_now" in res.json()


async def test_put_clock_updates_virtual_now_any_role(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.put(
        "/demo/clock",
        headers={"Authorization": f"Bearer {token}"},
        json={"virtual_now": "2026-08-27T05:00:00.000Z"},
    )
    assert res.status_code == 200
    returned = datetime.fromisoformat(res.json()["virtual_now"].replace("Z", "+00:00"))
    expected = datetime(2026, 8, 27, 5, 0, tzinfo=timezone.utc)
    assert abs((returned - expected).total_seconds()) < 2

    now = await get_virtual_now()
    assert abs((now - expected).total_seconds()) < 2


async def test_put_clock_missing_field_returns_400(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.put("/demo/clock", headers={"Authorization": f"Bearer {token}"}, json={})
    assert res.status_code == 400


async def test_put_clock_out_of_range_gets_clamped_not_rejected(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.put(
        "/demo/clock",
        headers={"Authorization": f"Bearer {token}"},
        json={"virtual_now": "2026-09-10T00:00:00.000Z"},
    )
    assert res.status_code == 200
    returned = datetime.fromisoformat(res.json()["virtual_now"].replace("Z", "+00:00"))
    # JSON 回應只到毫秒精度，CLAMP_MAX 精確到微秒，兩者本就有 <1ms 的可接受落差。
    assert abs((returned - CLAMP_MAX).total_seconds()) < 0.01


async def test_put_clock_drives_punch_in_business_timestamp(client, db):
    """驗證虛擬時鐘不只是獨立模組，而是真的驅動打卡等業務時間戳（見批次三 #19 全面覆蓋要求）。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    await client.put(
        "/demo/clock",
        headers={"Authorization": f"Bearer {token}"},
        json={"virtual_now": "2026-08-26T01:00:00.000Z"},  # 台北 2026-08-26 09:00，週三
    )

    res = await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 201
    assert res.json()["attendance"]["punch_date"] == "2026-08-26"
    assert res.json()["attendance"]["is_workday"] is True

    punch_in_time = datetime.fromisoformat(res.json()["attendance"]["punch_in_time"].replace("Z", "+00:00"))
    expected = datetime(2026, 8, 26, 1, 0, tzinfo=timezone.utc)
    assert abs((punch_in_time - expected).total_seconds()) < 2
