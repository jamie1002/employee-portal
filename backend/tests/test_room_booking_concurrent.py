"""≒ Node 版 roomBooking.concurrent.test.js。SPEC §9.3 必測邊界：併發預約。

並行正確性由資料庫排除約束保證，而非應用層預檢；斷言重點是「不會兩筆都成功」。
"""
import asyncio
from unittest.mock import AsyncMock, patch

from app.services import room_booking as room_booking_service


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_concurrent_same_slot_exactly_one_succeeds(client, db):
    await db.execute("DELETE FROM room_bookings")
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    async def submit(token):
        return await client.post(
            "/room-bookings",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "room_id": 3,
                "title": "搶場地",
                "start_time": "2026-02-01T09:00:00+08:00",
                "end_time": "2026-02-01T10:00:00+08:00",
            },
        )

    res_a, res_b = await asyncio.gather(submit(employee_token), submit(manager_token))
    statuses = sorted([res_a.status_code, res_b.status_code])

    assert statuses == [201, 409]
    assert all(status < 500 for status in statuses)

    count_row = await db.fetchrow(
        "SELECT COUNT(*)::int AS count FROM room_bookings WHERE room_id = 3 AND status = 'confirmed'"
    )
    assert count_row["count"] == 1


async def test_bypassing_precheck_still_hits_db_constraint(client, db):
    await db.execute("DELETE FROM room_bookings")
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    first_res = await client.post(
        "/room-bookings",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "room_id": 4,
            "title": "既有預約",
            "start_time": "2026-02-02T09:00:00+08:00",
            "end_time": "2026-02-02T10:00:00+08:00",
        },
    )
    assert first_res.status_code == 201

    with patch.object(
        room_booking_service.room_booking_repository, "find_conflicts", new=AsyncMock(return_value=[])
    ):
        second_res = await client.post(
            "/room-bookings",
            headers={"Authorization": f"Bearer {manager_token}"},
            json={
                "room_id": 4,
                "title": "繞過預檢的重複預約",
                "start_time": "2026-02-02T09:00:00+08:00",
                "end_time": "2026-02-02T10:00:00+08:00",
            },
        )

    assert second_res.status_code == 409
