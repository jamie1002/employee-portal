"""≒ Node 版 settings.test.js。"""
import asyncpg
import pytest


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_get_settings_ok(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/settings", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert not isinstance(res.json()["settings"], list)
    assert res.json()["settings"]["work_start_time"] == "09:00:00"
    assert res.json()["settings"]["work_end_time"] == "18:00:00"
    assert res.json()["settings"]["grace_period_minutes"] == 10


async def test_get_settings_requires_auth(client):
    res = await client.get("/settings")
    assert res.status_code == 401


VALID_PAYLOAD = {
    "work_start_time": "08:30",
    "work_end_time": "17:30",
    "grace_period_minutes": 15,
    "lunch_start_time": "12:00",
    "lunch_end_time": "13:00",
}


async def test_admin_update_settings(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put("/settings", headers={"Authorization": f"Bearer {token}"}, json=VALID_PAYLOAD)
    assert res.status_code == 200
    assert res.json()["settings"]["grace_period_minutes"] == 15


async def test_non_admin_update_forbidden_and_unchanged(client, db):
    before = await db.fetchrow("SELECT * FROM system_settings WHERE id = 1")

    manager_token = await _login(client, "manager@demo.com", "Manager123!")
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    manager_res = await client.put("/settings", headers={"Authorization": f"Bearer {manager_token}"}, json=VALID_PAYLOAD)
    employee_res = await client.put("/settings", headers={"Authorization": f"Bearer {employee_token}"}, json=VALID_PAYLOAD)

    assert manager_res.status_code == 403
    assert employee_res.status_code == 403

    after = await db.fetchrow("SELECT * FROM system_settings WHERE id = 1")
    assert dict(after) == dict(before)


_LUNCH = {"lunch_start_time": "12:00", "lunch_end_time": "13:00"}


async def test_end_time_before_or_equal_start_time_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")

    earlier = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "18:00", "work_end_time": "09:00", "grace_period_minutes": 10, **_LUNCH},
    )
    assert earlier.status_code == 400

    equal = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "09:00", "work_end_time": "09:00", "grace_period_minutes": 10, **_LUNCH},
    )
    assert equal.status_code == 400


async def test_grace_period_out_of_range_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")

    negative = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": -1, **_LUNCH},
    )
    assert negative.status_code == 400

    too_large = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": 241, **_LUNCH},
    )
    assert too_large.status_code == 400


async def test_bad_time_format_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "9:00", "work_end_time": "18:00", "grace_period_minutes": 10, **_LUNCH},
    )
    assert res.status_code == 400


async def test_lunch_missing_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": 10},
    )
    assert res.status_code == 400


async def test_lunch_outside_work_hours_returns_400(client):
    """v1.5：午休時間開放設定後須驗證區間順序，
    否則彈性工時演算法（到班延遲量／浮動午休）會算出不合理的結果。"""
    token = await _login(client, "admin@demo.com", "Admin123!")

    lunch_before_work_start = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={
            "work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": 10,
            "lunch_start_time": "08:00", "lunch_end_time": "13:00",
        },
    )
    assert lunch_before_work_start.status_code == 400

    lunch_after_work_end = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={
            "work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": 10,
            "lunch_start_time": "12:00", "lunch_end_time": "19:00",
        },
    )
    assert lunch_after_work_end.status_code == 400

    lunch_start_after_end = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={
            "work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": 10,
            "lunch_start_time": "13:00", "lunch_end_time": "12:00",
        },
    )
    assert lunch_start_after_end.status_code == 400


async def test_admin_update_settings_persists_lunch_times(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={
            "work_start_time": "08:30", "work_end_time": "17:30", "grace_period_minutes": 15,
            "lunch_start_time": "12:30", "lunch_end_time": "13:30",
        },
    )
    assert res.status_code == 200
    assert res.json()["settings"]["lunch_start_time"] == "12:30:00"
    assert res.json()["settings"]["lunch_end_time"] == "13:30:00"


async def test_system_settings_single_row_constraint(db):
    with pytest.raises(asyncpg.PostgresError):
        await db.execute(
            "INSERT INTO system_settings (id, work_start_time, work_end_time, grace_period_minutes) "
            "VALUES (2, '09:00', '18:00', 10)"
        )

    count = await db.fetchrow("SELECT COUNT(*) AS count FROM system_settings")
    assert count["count"] == 1
