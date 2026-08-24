"""≒ Node 版 room.test.js。"""


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_four_rooms_with_full_fields(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get("/rooms", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert len(res.json()["rooms"]) == 4
    for room in res.json()["rooms"]:
        assert "id" in room
        assert "name" in room
        assert "capacity" in room
        assert "location_info" in room


async def test_requires_auth(client):
    res = await client.get("/rooms")
    assert res.status_code == 401


async def test_consistent_order_across_calls(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res1 = await client.get("/rooms", headers={"Authorization": f"Bearer {token}"})
    res2 = await client.get("/rooms", headers={"Authorization": f"Bearer {token}"})
    ids1 = [r["id"] for r in res1.json()["rooms"]]
    ids2 = [r["id"] for r in res2.json()["rooms"]]
    assert ids1 == ids2 == [1, 2, 3, 4]
