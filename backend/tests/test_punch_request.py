"""≒ Node 版 punchRequest.test.js。"""
import pytest


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


@pytest.fixture
async def tokens(client, db):
    await db.execute("DELETE FROM punch_requests")
    return {
        "employee": await _login(client, "employee@demo.com", "Employee123!"),
        "manager": await _login(client, "manager@demo.com", "Manager123!"),
    }


async def test_type_in_create_success(client, tokens):
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00", "reason": "忘記打卡"},
    )
    assert res.status_code == 201
    assert res.json()["request"]["status"] == "pending"
    assert res.json()["request"]["user_id"] == 3


async def test_type_in_missing_requested_in_time_returns_400(client, tokens):
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "reason": "忘記打卡"},
    )
    assert res.status_code == 400


async def test_type_both_missing_one_side_returns_400(client, tokens):
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "both", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00", "reason": "忘記打卡"},
    )
    assert res.status_code == 400


async def test_future_target_date_returns_400(client, tokens):
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2099-01-01", "requested_in_time": "2099-01-01T09:00:00+08:00", "reason": "忘記打卡"},
    )
    assert res.status_code == 400


async def test_type_both_out_before_in_returns_400(client, tokens):
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={
            "type": "both", "target_date": "2026-01-10",
            "requested_in_time": "2026-01-10T18:00:00+08:00", "requested_out_time": "2026-01-10T09:00:00+08:00",
            "reason": "忘記打卡",
        },
    )
    assert res.status_code == 400


async def test_missing_reason_returns_400(client, tokens):
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00"},
    )
    assert res.status_code == 400


async def test_smuggled_user_id_ignored(client, tokens):
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={
            "type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00",
            "reason": "忘記打卡", "user_id": 1,
        },
    )
    assert res.status_code == 201
    assert res.json()["request"]["user_id"] == 3


async def test_duplicate_pending_same_day_different_type_returns_409(client, tokens):
    await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={
            "type": "both", "target_date": "2026-01-10",
            "requested_in_time": "2026-01-10T09:00:00+08:00", "requested_out_time": "2026-01-10T18:00:00+08:00",
            "reason": "不上下班卡",
        },
    )
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:05:00+08:00", "reason": "又想補上班卡"},
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "DUPLICATE_PUNCH_REQUEST"


async def test_resubmit_after_rejection_allowed(client, tokens):
    create_res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00", "reason": "忘記打卡"},
    )
    await client.patch(
        f"/punch-requests/{create_res.json()['request']['id']}/review",
        headers={"Authorization": f"Bearer {tokens['manager']}"},
        json={"action": "reject", "review_note": "證據不足"},
    )
    res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00", "reason": "補齊證據重新申請"},
    )
    assert res.status_code == 201


async def test_my_requests_only_own_ignores_other_user_id_param(client, tokens):
    await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00", "reason": "忘記打卡"},
    )
    res = await client.get(
        "/punch-requests/me", params={"user_id": 1}, headers={"Authorization": f"Bearer {tokens['employee']}"}
    )
    assert res.status_code == 200
    assert all(r["user_id"] == 3 for r in res.json()["requests"])


async def test_status_filter_and_reviewed_fields(client, tokens):
    create_res = await client.post(
        "/punch-requests", headers={"Authorization": f"Bearer {tokens['employee']}"},
        json={"type": "in", "target_date": "2026-01-10", "requested_in_time": "2026-01-10T09:00:00+08:00", "reason": "忘記打卡"},
    )
    request_id = create_res.json()["request"]["id"]

    await client.patch(
        f"/punch-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {tokens['manager']}"},
        json={"action": "reject", "review_note": "證明文件不足"},
    )

    pending_res = await client.get(
        "/punch-requests/me", params={"status": "pending"}, headers={"Authorization": f"Bearer {tokens['employee']}"}
    )
    assert pending_res.json()["requests"] == []

    rejected_res = await client.get(
        "/punch-requests/me", params={"status": "rejected"}, headers={"Authorization": f"Bearer {tokens['employee']}"}
    )
    assert len(rejected_res.json()["requests"]) == 1
    assert rejected_res.json()["requests"][0]["reviewer_name"] == "部門主管"
    assert rejected_res.json()["requests"][0]["reviewed_at"]
    assert rejected_res.json()["requests"][0]["review_note"] == "證明文件不足"
