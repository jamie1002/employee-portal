"""≒ Node 版 roomBooking.permission.test.js。"""
import pytest


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


@pytest.fixture
async def tokens(client, db):
    await db.execute("DELETE FROM room_bookings")
    return {
        "employee": await _login(client, "employee@demo.com", "Employee123!"),
        "manager": await _login(client, "manager@demo.com", "Manager123!"),
        "admin": await _login(client, "admin@demo.com", "Admin123!"),
    }


async def test_booking_success_user_id_from_token(client, tokens):
    res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "團隊會議", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    assert res.status_code == 201
    assert res.json()["booking"]["user_id"] == 3


async def test_smuggled_user_id_ignored(client, tokens):
    res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={
            "room_id": 1, "title": "團隊會議", "start_time": "2026-03-05T09:00:00+08:00",
            "end_time": "2026-03-05T10:00:00+08:00", "user_id": 1,
        },
    )
    assert res.status_code == 201
    assert res.json()["booking"]["user_id"] == 3


async def test_missing_required_field_returns_400(client, tokens):
    res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "團隊會議"},
    )
    assert res.status_code == 400


async def test_end_before_start_returns_400(client, tokens):
    res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "團隊會議", "start_time": "2026-03-05T10:00:00+08:00", "end_time": "2026-03-05T09:00:00+08:00"},
    )
    assert res.status_code == 400


async def test_cross_day_booking_returns_400(client, tokens):
    res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "跨日", "start_time": "2026-03-05T23:00:00+08:00", "end_time": "2026-03-06T01:00:00+08:00"},
    )
    assert res.status_code == 400


async def test_nonexistent_room_returns_404(client, tokens):
    res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 999, "title": "不存在場地", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    assert res.status_code == 404


async def test_list_by_date_includes_room_and_booker_names(client, tokens):
    await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "會議A", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['manager']}"},
        json={"room_id": 2, "title": "會議B", "start_time": "2026-03-05T11:00:00+08:00", "end_time": "2026-03-05T12:00:00+08:00"},
    )

    res = await client.get(
        "/room-bookings", params={"date": "2026-03-05"}, headers={"Authorization": f"Bearer {tokens['employee']}"}
    )
    assert res.status_code == 200
    assert len(res.json()["bookings"]) == 2
    assert res.json()["bookings"][0]["room_name"]
    assert res.json()["bookings"][0]["booked_by_name"]


async def test_filter_by_room_excludes_cancelled_by_default(client, tokens):
    create_res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "會議A", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['manager']}"},
        json={"room_id": 2, "title": "會議B", "start_time": "2026-03-05T11:00:00+08:00", "end_time": "2026-03-05T12:00:00+08:00"},
    )
    await client.patch(
        f"/room-bookings/{create_res.json()['booking']['id']}/cancel",
        headers={"Authorization": f"Bearer {tokens['employee']}"},
    )

    res = await client.get(
        "/room-bookings", params={"date": "2026-03-05", "room_id": 1}, headers={"Authorization": f"Bearer {tokens['employee']}"}
    )
    assert res.status_code == 200
    assert res.json()["bookings"] == []


async def test_no_data_returns_empty_array(client, tokens):
    res = await client.get(
        "/room-bookings", params={"date": "2099-12-31"}, headers={"Authorization": f"Bearer {tokens['employee']}"}
    )
    assert res.status_code == 200
    assert res.json()["bookings"] == []


async def test_owner_can_cancel_own_booking(client, tokens):
    create_res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "會議A", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    res = await client.patch(
        f"/room-bookings/{create_res.json()['booking']['id']}/cancel",
        headers={"Authorization": f"Bearer {tokens['employee']}"},
    )
    assert res.status_code == 200
    assert res.json()["booking"]["status"] == "cancelled"


async def test_employee_cancel_others_booking_forbidden(client, tokens, db):
    create_res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['manager']}"},
        json={"room_id": 1, "title": "主管的會議", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    res = await client.patch(
        f"/room-bookings/{create_res.json()['booking']['id']}/cancel",
        headers={"Authorization": f"Bearer {tokens['employee']}"},
    )
    assert res.status_code == 403

    check = await db.fetchrow("SELECT status FROM room_bookings WHERE id = $1", create_res.json()["booking"]["id"])
    assert check["status"] == "confirmed"


async def test_admin_cancel_others_booking_ok(client, tokens):
    create_res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "員工的會議", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    res = await client.patch(
        f"/room-bookings/{create_res.json()['booking']['id']}/cancel",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    )
    assert res.status_code == 200


async def test_admin_delete_ok_non_admin_forbidden(client, tokens, db):
    create_res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "員工的會議", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    booking_id = create_res.json()["booking"]["id"]

    forbidden_res = await client.delete(f"/room-bookings/{booking_id}", headers={"Authorization": f"Bearer {tokens['employee']}"})
    assert forbidden_res.status_code == 403

    res = await client.delete(f"/room-bookings/{booking_id}", headers={"Authorization": f"Bearer {tokens['admin']}"})
    assert res.status_code == 200

    check = await db.fetch("SELECT id FROM room_bookings WHERE id = $1", booking_id)
    assert len(check) == 0


async def test_cancel_then_rebook_same_slot(client, tokens):
    create_res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "會議A", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    await client.patch(
        f"/room-bookings/{create_res.json()['booking']['id']}/cancel",
        headers={"Authorization": f"Bearer {tokens['employee']}"},
    )
    res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['manager']}"},
        json={"room_id": 1, "title": "新的會議", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    assert res.status_code == 201


async def test_double_cancel_conflict_and_missing_id(client, tokens):
    create_res = await client.post(
        "/room-bookings", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"room_id": 1, "title": "會議A", "start_time": "2026-03-05T09:00:00+08:00", "end_time": "2026-03-05T10:00:00+08:00"},
    )
    booking_id = create_res.json()["booking"]["id"]

    await client.patch(f"/room-bookings/{booking_id}/cancel", headers={"Authorization": f"Bearer {tokens['employee']}"})

    dup_res = await client.patch(f"/room-bookings/{booking_id}/cancel", headers={"Authorization": f"Bearer {tokens['employee']}"})
    assert dup_res.status_code == 409

    missing_res = await client.patch("/room-bookings/999999/cancel", headers={"Authorization": f"Bearer {tokens['employee']}"})
    assert missing_res.status_code == 404
