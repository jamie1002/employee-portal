"""≒ Node 版 demo.reset.test.js（示範資料重置端點）。"""
from unittest.mock import AsyncMock, patch

from app.config.business_tables import BUSINESS_TABLES
from app.services import demo as demo_service
from app.services import demo_seed


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_admin_reset_returns_counts(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post("/demo/reset", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    counts = res.json()["counts"]
    assert counts["users"] > 0
    assert set(counts.keys()) == set(BUSINESS_TABLES)


async def test_non_admin_forbidden_no_change(client, db):
    before = await db.fetchrow("SELECT COUNT(*) AS count FROM users")

    manager_token = await _login(client, "manager@demo.com", "Manager123!")
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    manager_res = await client.post("/demo/reset", headers={"Authorization": f"Bearer {manager_token}"})
    employee_res = await client.post("/demo/reset", headers={"Authorization": f"Bearer {employee_token}"})
    no_auth_res = await client.post("/demo/reset")

    assert manager_res.status_code == 403
    assert employee_res.status_code == 403
    assert no_auth_res.status_code == 401

    after = await db.fetchrow("SELECT COUNT(*) AS count FROM users")
    assert after["count"] == before["count"]


async def test_extra_data_removed_after_reset(client, db):
    admin_token = await _login(client, "admin@demo.com", "Admin123!")
    await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {admin_token}"},
        json={"room_id": 1, "title": "額外預約", "start_time": "2026-09-01T09:00:00+08:00", "end_time": "2026-09-01T10:00:00+08:00"},
    )

    res = await client.post("/demo/reset", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200

    check = await db.fetch("SELECT id FROM room_bookings WHERE title = '額外預約'")
    assert len(check) == 0


async def test_demo_accounts_locked_and_first_login_false_after_reset(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    res = await client.post("/demo/reset", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200

    for email, password in [
        ("admin@demo.com", "Admin123!"),
        ("manager@demo.com", "Manager123!"),
        ("employee@demo.com", "Employee123!"),
    ]:
        login_res = await client.post("/auth/login", json={"email": email, "password": password})
        assert login_res.status_code == 200
        assert login_res.json()["user"]["is_first_login"] is False


async def test_id_restarts_after_reset_restart_identity(client, db):
    token = await _login(client, "admin@demo.com", "Admin123!")
    await client.post("/demo/reset", headers={"Authorization": f"Bearer {token}"})

    seed_count = await db.fetchrow("SELECT COUNT(*) AS count FROM users")

    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "新使用者", "email": "identity-check@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    assert res.json()["user"]["id"] == seed_count["count"] + 1


async def test_reset_twice_succeeds_with_same_result(client):
    token = await _login(client, "admin@demo.com", "Admin123!")
    first = await client.post("/demo/reset", headers={"Authorization": f"Bearer {token}"})
    second = await client.post("/demo/reset", headers={"Authorization": f"Bearer {token}"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["counts"] == second.json()["counts"]


async def test_seed_failure_rolls_back_everything(client, db):
    token = await _login(client, "admin@demo.com", "Admin123!")

    with patch.object(demo_service, "demo_seed", new=demo_seed):
        with patch.object(demo_seed, "run_seed", new=AsyncMock(side_effect=RuntimeError("模擬 seed 失敗"))):
            res = await client.post("/demo/reset", headers={"Authorization": f"Bearer {token}"})

    assert res.status_code == 500

    # 交易回滾：仍能以既有帳號登入（TRUNCATE 未真正生效）。
    login_res = await client.post("/auth/login", json={"email": "admin@demo.com", "password": "Admin123!"})
    assert login_res.status_code == 200
