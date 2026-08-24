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


VALID_PAYLOAD = {"work_start_time": "08:30", "work_end_time": "17:30", "grace_period_minutes": 15}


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


async def test_end_time_before_or_equal_start_time_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")

    earlier = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "18:00", "work_end_time": "09:00", "grace_period_minutes": 10},
    )
    assert earlier.status_code == 400

    equal = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "09:00", "work_end_time": "09:00", "grace_period_minutes": 10},
    )
    assert equal.status_code == 400


async def test_grace_period_out_of_range_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")

    negative = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": -1},
    )
    assert negative.status_code == 400

    too_large = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "09:00", "work_end_time": "18:00", "grace_period_minutes": 241},
    )
    assert too_large.status_code == 400


async def test_bad_time_format_returns_400(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.put(
        "/settings", headers={"Authorization": f"Bearer {token}"},
        json={"work_start_time": "9:00", "work_end_time": "18:00", "grace_period_minutes": 10},
    )
    assert res.status_code == 400


async def test_system_settings_single_row_constraint(db):
    with pytest.raises(asyncpg.PostgresError):
        await db.execute(
            "INSERT INTO system_settings (id, work_start_time, work_end_time, grace_period_minutes) "
            "VALUES (2, '09:00', '18:00', 10)"
        )

    count = await db.fetchrow("SELECT COUNT(*) AS count FROM system_settings")
    assert count["count"] == 1
