"""≒ Node 版 requestReview.permission.test.js。SPEC §9.3 必測邊界：manager 審跨部門單 403、
任何人審自己的單 403，三種申請單各驗證一次確認共用 service 行為一致。
"""
import pytest

REQUEST_TYPES = [
    {
        "table": "punch_requests",
        "create_path": "/punch-requests",
        "pending_path": "/punch-requests/pending",
        "review_path": lambda rid: f"/punch-requests/{rid}/review",
        "body": {
            "type": "in", "target_date": "2026-01-15",
            "requested_in_time": "2026-01-15T09:00:00+08:00", "reason": "忘記打卡",
        },
        "insert_sql": (
            """INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, reason)
               VALUES ($1, '2026-01-15', 'in', '2026-01-15T09:00:00+08:00', '忘記打卡') RETURNING id"""
        ),
    },
    {
        "table": "leave_requests",
        "create_path": "/leave-requests",
        "pending_path": "/leave-requests/pending",
        "review_path": lambda rid: f"/leave-requests/{rid}/review",
        "body": {
            "leave_type": "事假", "start_time": "2026-01-15T09:00:00+08:00",
            "end_time": "2026-01-15T18:00:00+08:00", "reason": "個人事務",
        },
        "insert_sql": (
            """INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason)
               VALUES ($1, '事假', '2026-01-15T09:00:00+08:00', '2026-01-15T18:00:00+08:00', 9, '個人事務')
               RETURNING id"""
        ),
    },
    {
        "table": "overtime_requests",
        "create_path": "/overtime-requests",
        "pending_path": "/overtime-requests/pending",
        "review_path": lambda rid: f"/overtime-requests/{rid}/review",
        "body": {"start_time": "2026-01-15T18:00:00+08:00", "end_time": "2026-01-15T20:00:00+08:00", "reason": "加班"},
        "insert_sql": (
            """INSERT INTO overtime_requests (user_id, start_time, end_time, hours, reason)
               VALUES ($1, '2026-01-15T18:00:00+08:00', '2026-01-15T20:00:00+08:00', 2, '加班') RETURNING id"""
        ),
    },
]


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def _insert_raw_request(db, request_type, user_id):
    row = await db.fetchrow(request_type["insert_sql"], user_id)
    return row["id"]


@pytest.mark.parametrize("request_type", REQUEST_TYPES, ids=lambda t: t["table"])
class TestReviewStateMachine:
    async def test_approve_pending(self, client, request_type):
        employee_token = await _login(client, "employee@demo.com", "Employee123!")
        manager_token = await _login(client, "manager@demo.com", "Manager123!")

        create_res = await client.post(
            request_type["create_path"], headers={"Authorization": f"Bearer {employee_token}"}, json=request_type["body"]
        )
        request_id = create_res.json()["request"]["id"]

        res = await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "approve"},
        )
        assert res.status_code == 200
        assert res.json()["request"]["status"] == "approved"
        assert res.json()["request"]["reviewer_id"] == 2
        assert res.json()["request"]["reviewed_at"]

    async def test_reject_with_note(self, client, request_type):
        employee_token = await _login(client, "employee@demo.com", "Employee123!")
        manager_token = await _login(client, "manager@demo.com", "Manager123!")

        create_res = await client.post(
            request_type["create_path"], headers={"Authorization": f"Bearer {employee_token}"}, json=request_type["body"]
        )
        request_id = create_res.json()["request"]["id"]

        res = await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "reject", "review_note": "證明文件不足"},
        )
        assert res.status_code == 200
        assert res.json()["request"]["status"] == "rejected"
        assert res.json()["request"]["review_note"] == "證明文件不足"

    async def test_reject_without_note_returns_400(self, client, request_type):
        employee_token = await _login(client, "employee@demo.com", "Employee123!")
        manager_token = await _login(client, "manager@demo.com", "Manager123!")

        create_res = await client.post(
            request_type["create_path"], headers={"Authorization": f"Bearer {employee_token}"}, json=request_type["body"]
        )
        request_id = create_res.json()["request"]["id"]

        res = await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "reject"},
        )
        assert res.status_code == 400

    async def test_double_approve_returns_409_and_unchanged(self, client, db, request_type):
        employee_token = await _login(client, "employee@demo.com", "Employee123!")
        manager_token = await _login(client, "manager@demo.com", "Manager123!")

        create_res = await client.post(
            request_type["create_path"], headers={"Authorization": f"Bearer {employee_token}"}, json=request_type["body"]
        )
        request_id = create_res.json()["request"]["id"]

        await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "approve"},
        )
        second = await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "reject", "review_note": "想改成駁回"},
        )
        assert second.status_code == 409

        check = await db.fetchrow(f"SELECT status FROM {request_type['table']} WHERE id = $1", request_id)
        assert check["status"] == "approved"

    async def test_double_reject_returns_409(self, client, request_type):
        employee_token = await _login(client, "employee@demo.com", "Employee123!")
        manager_token = await _login(client, "manager@demo.com", "Manager123!")

        create_res = await client.post(
            request_type["create_path"], headers={"Authorization": f"Bearer {employee_token}"}, json=request_type["body"]
        )
        request_id = create_res.json()["request"]["id"]

        await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "reject", "review_note": "不核准"},
        )
        second = await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "approve"},
        )
        assert second.status_code == 409

    async def test_review_nonexistent_id_returns_404(self, client, request_type):
        manager_token = await _login(client, "manager@demo.com", "Manager123!")
        res = await client.patch(
            request_type["review_path"](999999),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "approve"},
        )
        assert res.status_code == 404

    async def test_invalid_action_returns_400(self, client, request_type):
        employee_token = await _login(client, "employee@demo.com", "Employee123!")
        manager_token = await _login(client, "manager@demo.com", "Manager123!")

        create_res = await client.post(
            request_type["create_path"], headers={"Authorization": f"Bearer {employee_token}"}, json=request_type["body"]
        )
        request_id = create_res.json()["request"]["id"]

        res = await client.patch(
            request_type["review_path"](request_id),
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"action": "cancel"},
        )
        assert res.status_code == 400


async def test_manager_reviews_same_department_ok(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    request_id = await _insert_raw_request(db, request_type, 3)
    res = await client.patch(
        request_type["review_path"](request_id), headers={"Authorization": f"Bearer {manager_token}"}, json={"action": "approve"}
    )
    assert res.status_code == 200


async def test_manager_reviews_cross_department_forbidden(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    cross_dept = await db.fetchrow(
        """INSERT INTO users (name, email, password_hash, role, department_id)
           VALUES ('跨部門員工', 'cross-dept-review@test.local', 'x', 'employee', 2) RETURNING id"""
    )
    request_id = await _insert_raw_request(db, request_type, cross_dept["id"])

    res = await client.patch(
        request_type["review_path"](request_id), headers={"Authorization": f"Bearer {manager_token}"}, json={"action": "approve"}
    )
    assert res.status_code == 403

    check = await db.fetchrow(f"SELECT status FROM {request_type['table']} WHERE id = $1", request_id)
    assert check["status"] == "pending"


async def test_admin_reviews_any_department_ok(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    admin_token = await _login(client, "admin@demo.com", "Admin123!")

    cross_dept = await db.fetchrow(
        """INSERT INTO users (name, email, password_hash, role, department_id)
           VALUES ('跨部門員工2', 'cross-dept-review2@test.local', 'x', 'employee', 2) RETURNING id"""
    )
    request_id = await _insert_raw_request(db, request_type, cross_dept["id"])

    res = await client.patch(
        request_type["review_path"](request_id), headers={"Authorization": f"Bearer {admin_token}"}, json={"action": "approve"}
    )
    assert res.status_code == 200


async def test_employee_calling_review_endpoint_forbidden(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    employee_token = await _login(client, "employee@demo.com", "Employee123!")

    request_id = await _insert_raw_request(db, request_type, 3)
    res = await client.patch(
        request_type["review_path"](request_id), headers={"Authorization": f"Bearer {employee_token}"}, json={"action": "approve"}
    )
    assert res.status_code == 403


async def test_manager_reviewing_own_request_forbidden(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    request_id = await _insert_raw_request(db, request_type, 2)
    res = await client.patch(
        request_type["review_path"](request_id), headers={"Authorization": f"Bearer {manager_token}"}, json={"action": "approve"}
    )
    assert res.status_code == 403


async def test_admin_reviewing_own_request_ok_no_deputy_exemption(client, db):
    """唯一管理者無代理人審核自己的申請，豁免自審限制 → 200。"""
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    admin_token = await _login(client, "admin@demo.com", "Admin123!")

    request_id = await _insert_raw_request(db, request_type, 1)
    res = await client.patch(
        request_type["review_path"](request_id), headers={"Authorization": f"Bearer {admin_token}"}, json={"action": "approve"}
    )
    assert res.status_code == 200

    check = await db.fetchrow(f"SELECT status, reviewer_id FROM {request_type['table']} WHERE id = $1", request_id)
    assert check["status"] == "approved"
    assert check["reviewer_id"] == 1


async def test_manager_pending_list_scoped_to_department_excludes_self(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    cross_dept = await db.fetchrow(
        """INSERT INTO users (name, email, password_hash, role, department_id)
           VALUES ('跨部門員工3', 'cross-dept-review3@test.local', 'x', 'employee', 2) RETURNING id"""
    )
    await _insert_raw_request(db, request_type, 3)
    await _insert_raw_request(db, request_type, cross_dept["id"])
    await _insert_raw_request(db, request_type, 2)

    res = await client.get(request_type["pending_path"], headers={"Authorization": f"Bearer {manager_token}"})
    assert res.status_code == 200
    assert len(res.json()["requests"]) == 1
    assert res.json()["requests"][0]["user_id"] == 3


async def test_admin_pending_list_includes_all_including_self(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    admin_token = await _login(client, "admin@demo.com", "Admin123!")

    cross_dept = await db.fetchrow(
        """INSERT INTO users (name, email, password_hash, role, department_id)
           VALUES ('跨部門員工4', 'cross-dept-review4@test.local', 'x', 'employee', 2) RETURNING id"""
    )
    await _insert_raw_request(db, request_type, 3)
    await _insert_raw_request(db, request_type, cross_dept["id"])
    await _insert_raw_request(db, request_type, 1)

    res = await client.get(request_type["pending_path"], headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    user_ids = sorted(r["user_id"] for r in res.json()["requests"])
    assert user_ids == sorted([1, 3, cross_dept["id"]])


async def test_pending_list_includes_applicant_name_and_department(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    await _insert_raw_request(db, request_type, 3)
    res = await client.get(request_type["pending_path"], headers={"Authorization": f"Bearer {manager_token}"})
    assert res.status_code == 200
    assert res.json()["requests"][0]["applicant_name"] == "一般員工"
    assert res.json()["requests"][0]["department_name"] == "資訊部"


async def test_employee_calling_pending_list_forbidden(client):
    request_type = REQUEST_TYPES[0]
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.get(request_type["pending_path"], headers={"Authorization": f"Bearer {employee_token}"})
    assert res.status_code == 403


async def test_empty_pending_list_returns_200_empty_array(client, db):
    request_type = REQUEST_TYPES[0]
    await db.execute(f"DELETE FROM {request_type['table']}")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    res = await client.get(request_type["pending_path"], headers={"Authorization": f"Bearer {manager_token}"})
    assert res.status_code == 200
    assert res.json()["requests"] == []
