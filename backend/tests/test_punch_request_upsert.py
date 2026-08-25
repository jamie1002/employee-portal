"""≒ Node 版 punchRequest.upsert.test.js。SPEC §9.3 必測邊界：補打卡核准後的生效值合併。

v1.5：核准不再覆寫 attendances（見 README「出勤資料純衍生」技術決策）——這裡測的
COALESCE 合併邏輯改成在讀取端（attendance_effective.resolve_one()）進行：
`effective_punch_in_time = 已核准補打卡的 requested_in_time or 原始 punch_in_time`，
下班時間同理。原始出勤列（若存在）完全不受核准影響，這是本檔案要驗證的核心。
"""
from freezegun import freeze_time

from app.services import attendance_effective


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


async def test_existing_raw_record_untouched_effective_reflects_approval(client, db):
    """核准後原始出勤列完全不被覆寫，生效值改讀申請單的值。"""
    from app.utils.datetime_utils import zoned_time_to_utc

    original_in = zoned_time_to_utc(2026, 1, 15, 9, 5, "Asia/Taipei")
    await _insert_attendance(
        db, punch_date="2026-01-15", punch_in_time=original_in,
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

    raw = await db.fetchrow("SELECT punch_in_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-15'")
    assert raw["punch_in_time"] == original_in  # 原始列不受核准影響

    resolved = await attendance_effective.resolve_one(3, "2026-01-15")
    assert resolved["effective_punch_in_time"] == zoned_time_to_utc(2026, 1, 15, 8, 55, "Asia/Taipei")
    assert resolved["is_adjusted"] is True


async def test_no_existing_record_effective_still_resolves(client, db):
    """當天完全沒有原始出勤列，核准後也不會憑空產生一筆——生效值改由申請單直接合成。"""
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
    assert check["count"] == 0  # v1.5：核准不再寫入 attendances

    resolved = await attendance_effective.resolve_one(3, "2026-01-16")
    assert resolved is not None
    assert resolved["effective_status"] == "normal"
    assert resolved["effective_work_hours"] == 8.0


async def test_type_in_preserves_existing_punch_out_effective(client, db):
    """最關鍵一項：type='in' 且該日已有 punch_out_time → 生效下班時間仍然保留原始值。"""
    from app.utils.datetime_utils import zoned_time_to_utc

    existing_out = zoned_time_to_utc(2026, 1, 18, 18, 10, "Asia/Taipei")
    await _insert_attendance(
        db, punch_date="2026-01-18",
        punch_in_time=zoned_time_to_utc(2026, 1, 18, 9, 25, "Asia/Taipei"),
        punch_out_time=existing_out, status="late",
    )
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-18", "requested_in_time": taipei("2026-01-18T09:00:00")},
    )
    res = await _approve(client, manager_token, req["id"])
    assert res.status_code == 200

    resolved = await attendance_effective.resolve_one(3, "2026-01-18")
    assert resolved["effective_punch_in_time"] == zoned_time_to_utc(2026, 1, 18, 9, 0, "Asia/Taipei")
    assert resolved["effective_punch_out_time"] == existing_out


async def test_type_out_preserves_existing_punch_in_effective(client, db):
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

    resolved = await attendance_effective.resolve_one(3, "2026-01-19")
    assert resolved["effective_punch_in_time"] == existing_in
    assert resolved["effective_punch_out_time"] == zoned_time_to_utc(2026, 1, 19, 18, 0, "Asia/Taipei")


async def test_type_both_overrides_both_effective(client, db):
    from app.utils.datetime_utils import zoned_time_to_utc

    await _insert_attendance(
        db, punch_date="2026-01-20",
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

    resolved = await attendance_effective.resolve_one(3, "2026-01-20")
    assert resolved["effective_punch_in_time"] == zoned_time_to_utc(2026, 1, 20, 9, 0, "Asia/Taipei")
    assert resolved["effective_punch_out_time"] == zoned_time_to_utc(2026, 1, 20, 18, 0, "Asia/Taipei")


async def test_reject_leaves_attendance_and_effective_unchanged(client, db):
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

    resolved = await attendance_effective.resolve_one(3, "2026-01-21")
    assert resolved["effective_punch_in_time"] == existing_in  # 被駁回的申請不影響生效值
    assert resolved["is_adjusted"] is False


async def test_status_recalculated_late_to_normal_effective(client, db):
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

    raw = await db.fetchrow("SELECT status FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-22'")
    assert raw["status"] == "late"  # 原始列的 status 不變

    resolved = await attendance_effective.resolve_one(3, "2026-01-22")
    assert resolved["effective_status"] == "normal"


async def test_status_recalculated_normal_to_late_effective(client, db):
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

    resolved = await attendance_effective.resolve_one(3, "2026-01-23")
    assert resolved["effective_status"] == "late"


async def test_effective_status_matches_normal_punch_via_shared_judge_function(client, db):
    """補打卡指定的時間與正常打卡相同時間 → 兩者生效 status 完全相同（共用判定函式）。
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

    resolved = await attendance_effective.resolve_one(3, "2026-02-03")
    assert resolved["effective_status"] == normal_status


async def test_effective_work_hours_recalculated_when_both_present(client, db):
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

    resolved = await attendance_effective.resolve_one(3, "2026-01-26")
    assert resolved["effective_work_hours"] == 8.0


async def test_effective_work_hours_null_when_only_one_side(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-27", "requested_in_time": taipei("2026-01-27T09:00:00")},
    )
    await _approve(client, manager_token, req["id"])

    resolved = await attendance_effective.resolve_one(3, "2026-01-27")
    assert resolved["effective_work_hours"] is None


async def test_punch_date_matches_target_date_no_timezone_shift(client, db):
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    req = await _create_punch_request(
        client, employee_token,
        {"type": "in", "target_date": "2026-01-28", "requested_in_time": taipei("2026-01-28T09:00:00")},
    )
    await _approve(client, manager_token, req["id"])

    resolved = await attendance_effective.resolve_one(3, "2026-01-28")
    assert resolved["punch_date"] == "2026-01-28"
