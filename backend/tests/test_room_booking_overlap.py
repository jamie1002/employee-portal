"""≒ Node 版 roomBooking.overlap.test.js。SPEC §9.3 必測邊界：場地重疊六種拓撲。"""
import pytest

BASE_DATE = "2026-01-10"


def iso(hhmm: str) -> str:
    return f"{BASE_DATE}T{hhmm}:00+08:00"


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


@pytest.fixture
async def employee_headers(client, db):
    await db.execute("DELETE FROM room_bookings")
    token = await _login(client, "employee@demo.com", "Employee123!")
    headers = {"Authorization": f"Bearer {token}"}
    res = await client.post(
        "/room-bookings",
        headers=headers,
        json={"room_id": 1, "title": "既有預約", "start_time": iso("09:00"), "end_time": iso("11:00")},
    )
    assert res.status_code == 201
    return headers


TOPOLOGIES = [
    ("完全相同的時段", "09:00", "11:00", 409),
    ("新時段被既有時段包含", "09:30", "10:30", 409),
    ("新時段包含既有時段", "08:00", "12:00", 409),
    ("新時段搭到既有時段前緣", "08:00", "10:00", 409),
    ("新時段搭到既有時段後緣", "10:00", "12:00", 409),
    ("首尾相接（緊接在後）", "11:00", "12:00", 201),
    ("首尾相接（緊接在前）", "08:00", "09:00", 201),
]


@pytest.mark.parametrize("label,start,end,expected_status", TOPOLOGIES)
async def test_overlap_topology(client, employee_headers, label, start, end, expected_status):
    res = await client.post(
        "/room-bookings",
        headers=employee_headers,
        json={"room_id": 1, "title": "新預約", "start_time": iso(start), "end_time": iso(end)},
    )
    assert res.status_code == expected_status, label


async def test_different_room_same_time(client, employee_headers):
    res = await client.post(
        "/room-bookings",
        headers=employee_headers,
        json={"room_id": 2, "title": "不同場地", "start_time": iso("09:00"), "end_time": iso("11:00")},
    )
    assert res.status_code == 201


async def test_cancelled_existing_allows_reuse(client, employee_headers, db):
    await db.execute("UPDATE room_bookings SET status = 'cancelled' WHERE room_id = 1")
    res = await client.post(
        "/room-bookings",
        headers=employee_headers,
        json={"room_id": 1, "title": "重新預約", "start_time": iso("09:00"), "end_time": iso("11:00")},
    )
    assert res.status_code == 201


async def test_conflict_message_contains_details(client, employee_headers):
    res = await client.post(
        "/room-bookings",
        headers=employee_headers,
        json={"room_id": 1, "title": "衝突預約", "start_time": iso("09:30"), "end_time": iso("10:30")},
    )
    assert res.status_code == 409
    message = res.json()["error"]["message"]
    assert "09:00" in message
    assert "11:00" in message
    assert "一般員工" in message
