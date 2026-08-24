"""≒ Node 版 punchRequest.upsert.test.js。SPEC §9.3 必測邊界：補打卡 COALESCE 驗證。"""
from unittest.mock import AsyncMock, patch

from freezegun import freeze_time

from app.repositories import attendance as attendance_repository


def taipei(date_time: str) -> str:
    return f"{date_time}+08:00"


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def _create_punch_request(client, token, body):
    payload = {"reason": "補打卡申請", **body}
    res = await client.post("/punch-requests", headers={"Authorization": f"Bearer {token}"}, json=payload)
    return res.json()["request"]


async def _approve(client, manager_token, request_id):
    return await client.patch(
        f"/punch-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )


async def _reject(client, manager_token, request_id, review_note="不核准"):
    return await client.patch(
        f"/punch-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "reject", "review_note": review_note},
    )


async def _insert_attendance(db, user_id=3, punch_date="2026-01-15", punch_in_time=None, punch_out_time=None, status="normal", work_hours=None):
    from app.utils.pg_types import pg_date

    row = await db.fetchrow(
        """INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
           VALUES ($1, $2, $3, $4, $5, $6) RETURNING id""",
        user_id, pg_date(punch_date), punch_in_time, punch_out_time, status, work_hours,
    )
    return row["id"]


async def test_existing_record_updated_not_500(client, db):
    from app.utils.datetime_utils import zoned_time_to_utc

    await _insert_attendance(
        db,
        punch_date="2026-01-15",
        punch_in_time=zoned_time_to_utc(2026, 1, 15, 9, 5, "Asia/Taipei"),
        punch_out_time=zoned_time_to_utc(2026, 1, 15, 18, 5, "Asia/Taipei"),
    )
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-15", "requested_in_time": taipei("2026-01-15T08:55:00")},
    )
    res = await _approve(client, manager_token, req["id"])
    assert res.status_code == 200

    check = await db.fetchrow("SELECT punch_in_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-15'")
    assert check["punch_in_time"] == zoned_time_to_utc(2026, 1, 15, 8, 55, "Asia/Taipei")


async def test_no_existing_record_creates_one(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {
            "type": "both", "target_date": "2026-01-16",
            "requested_in_time": taipei("2026-01-16T09:00:00"),
            "requested_out_time": taipei("2026-01-16T18:00:00"),
        },
    )
    res = await _approve(client, manager_token, req["id"])
    assert res.status_code == 200

    check = await db.fetchrow(
        "SELECT COUNT(*)::int AS count FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-16'"
    )
    assert check["count"] == 1


async def test_type_in_preserves_existing_punch_out_coalesce(client, db):
    """最關鍵一項：type='in' 且該日已有 punch_out_time → 核准後 punch_out_time 仍然保留。"""
    from app.utils.datetime_utils import zoned_time_to_utc

    existing_out = zoned_time_to_utc(2026, 1, 18, 18, 10, "Asia/Taipei")
    await _insert_attendance(
        db,
        punch_date="2026-01-18",
        punch_in_time=zoned_time_to_utc(2026, 1, 18, 9, 25, "Asia/Taipei"),
        punch_out_time=existing_out,
        status="late",
    )
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-18", "requested_in_time": taipei("2026-01-18T09:00:00")},
    )
    res = await _approve(client, manager_token, req["id"])
    assert res.status_code == 200

    check = await db.fetchrow(
        "SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-18'"
    )
    assert check["punch_in_time"] == zoned_time_to_utc(2026, 1, 18, 9, 0, "Asia/Taipei")
    assert check["punch_out_time"] is not None
    assert check["punch_out_time"] == existing_out


async def test_type_out_preserves_existing_punch_in(client, db):
    from app.utils.datetime_utils import zoned_time_to_utc

    existing_in = zoned_time_to_utc(2026, 1, 19, 9, 5, "Asia/Taipei")
    await _insert_attendance(db, punch_date="2026-01-19", punch_in_time=existing_in, punch_out_time=None)
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "out", "target_date": "2026-01-19", "requested_out_time": taipei("2026-01-19T18:00:00")},
    )
    res = await _approve(client, manager_token, req["id"])
    assert res.status_code == 200

    check = await db.fetchrow(
        "SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-19'"
    )
    assert check["punch_in_time"] == existing_in
    assert check["punch_out_time"] == zoned_time_to_utc(2026, 1, 19, 18, 0, "Asia/Taipei")


async def test_type_both_overrides_both(client, db):
    from app.utils.datetime_utils import zoned_time_to_utc

    await _insert_attendance(
        db,
        punch_date="2026-01-20",
        punch_in_time=zoned_time_to_utc(2026, 1, 20, 9, 25, "Asia/Taipei"),
        punch_out_time=zoned_time_to_utc(2026, 1, 20, 17, 0, "Asia/Taipei"),
        status="late",
    )
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {
            "type": "both", "target_date": "2026-01-20",
            "requested_in_time": taipei("2026-01-20T09:00:00"),
            "requested_out_time": taipei("2026-01-20T18:00:00"),
        },
    )
    await _approve(client, manager_token, req["id"])

    check = await db.fetchrow(
        "SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-20'"
    )
    assert check["punch_in_time"] == zoned_time_to_utc(2026, 1, 20, 9, 0, "Asia/Taipei")
    assert check["punch_out_time"] == zoned_time_to_utc(2026, 1, 20, 18, 0, "Asia/Taipei")


async def test_reject_leaves_attendance_unchanged(client, db):
    from app.utils.datetime_utils import zoned_time_to_utc

    existing_in = zoned_time_to_utc(2026, 1, 21, 9, 5, "Asia/Taipei")
    await _insert_attendance(db, punch_date="2026-01-21", punch_in_time=existing_in, punch_out_time=None)
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-21", "requested_in_time": taipei("2026-01-21T08:00:00")},
    )
    res = await _reject(client, manager_token, req["id"], "證據不足")
    assert res.status_code == 200

    check = await db.fetchrow(
        "SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-21'"
    )
    assert check["punch_in_time"] == existing_in
    assert check["punch_out_time"] is None


async def test_status_recalculated_late_to_normal(client, db):
    from app.utils.datetime_utils import zoned_time_to_utc

    await _insert_attendance(
        db, punch_date="2026-01-22",
        punch_in_time=zoned_time_to_utc(2026, 1, 22, 9, 25, "Asia/Taipei"),
        punch_out_time=None, status="late",
    )
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-22", "requested_in_time": taipei("2026-01-22T09:05:00")},
    )
    await _approve(client, manager_token, req["id"])

    check = await db.fetchrow("SELECT status FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-22'")
    assert check["status"] == "normal"


async def test_status_recalculated_normal_to_late(client, db):
    from app.utils.datetime_utils import zoned_time_to_utc

    await _insert_attendance(
        db, punch_date="2026-01-23",
        punch_in_time=zoned_time_to_utc(2026, 1, 23, 9, 5, "Asia/Taipei"),
        punch_out_time=None, status="normal",
    )
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-23", "requested_in_time": taipei("2026-01-23T09:25:00")},
    )
    await _approve(client, manager_token, req["id"])

    check = await db.fetchrow("SELECT status FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-23'")
    assert check["status"] == "late"


async def test_status_matches_normal_punch_via_shared_judge_function(client, db):
    """補打卡指定的時間與正常打卡相同時間 → 兩者 status 完全相同（共用判定函式）。
    兩個日期都須為工作日：2026-02-02、2026-02-03 皆為平日。
    """
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    with freeze_time("2026-02-02T01:05:00+00:00"):  # 台北 2026-02-02 09:05:00
        normal_punch_res = await client.post(
            "/attendance/punch-in", headers={"Authorization": f"Bearer {employee_token}"}
        )
    normal_status = normal_punch_res.json()["attendance"]["status"]

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-02-03", "requested_in_time": taipei("2026-02-03T09:05:00")},
    )
    await _approve(client, manager_token, req["id"])

    check = await db.fetchrow("SELECT status FROM attendances WHERE user_id = 3 AND punch_date = '2026-02-03'")
    assert check["status"] == normal_status


async def test_work_hours_recalculated_when_both_present(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {
            "type": "both", "target_date": "2026-01-26",
            "requested_in_time": taipei("2026-01-26T09:00:00"),
            "requested_out_time": taipei("2026-01-26T18:00:00"),
        },
    )
    await _approve(client, manager_token, req["id"])

    check = await db.fetchrow("SELECT work_hours FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-26'")
    assert check["work_hours"] == "8.00"


async def test_work_hours_null_when_only_one_side(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-27", "requested_in_time": taipei("2026-01-27T09:00:00")},
    )
    await _approve(client, manager_token, req["id"])

    check = await db.fetchrow("SELECT work_hours FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-27'")
    assert check["work_hours"] is None


async def test_punch_date_matches_target_date_no_timezone_shift(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-28", "requested_in_time": taipei("2026-01-28T09:00:00")},
    )
    await _approve(client, manager_token, req["id"])

    check = await db.fetchrow(
        "SELECT to_char(punch_date, 'YYYY-MM-DD') AS punch_date FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-28'"
    )
    assert check["punch_date"] == "2026-01-28"


async def test_transaction_rollback_on_attendance_write_failure(client, db):
    """交易回滾測試：出勤寫入失敗 → 申請單 status 仍為 pending。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-29", "requested_in_time": taipei("2026-01-29T09:00:00")},
    )

    with patch.object(
        attendance_repository, "upsert_attendance", new=AsyncMock(side_effect=RuntimeError("模擬出勤寫入失敗"))
    ):
        res = await _approve(client, manager_token, req["id"])
    assert res.status_code == 500

    check = await db.fetchrow("SELECT status FROM punch_requests WHERE id = $1", req["id"])
    assert check["status"] == "pending"
