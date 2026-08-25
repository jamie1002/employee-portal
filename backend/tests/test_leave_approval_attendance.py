"""批次二 #12 / v1.5：請假核准後，出勤「生效值」應正確反映請假狀態。

v1.5：核准不再覆寫 attendances（見 README「出勤資料純衍生」技術決策）——這裡改
驗證 attendance_effective.resolve_one() 讀取時能否正確判定整天請假、跨週末不誤判、
半天假不影響既有打卡紀錄。attendances 本身在請假核准前後應完全不受影響。
"""
from app.services import attendance_effective
from app.utils.pg_types import pg_date


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_full_day_leave_approval_reflected_as_on_leave_without_raw_row(client, db):
    """整天請假核准後，涵蓋的每個工作日「生效狀態」皆為 on_leave，即使 attendances
    完全沒有對應的原始出勤列（那幾天本來就沒有真正的打卡事件）。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    # 2026-07-06（週一）~ 2026-07-07（週二），兩個完整工作日，皆無既有出勤紀錄。
    # 歷史回填（backfill_history.py）用固定亂數種子，可能剛好也在這兩天給 user 3
    # 分配到已核准請假，先清掉避免與本測試新建的請假重疊、時數加倍。
    for d in ("2026-07-06", "2026-07-07"):
        await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d))
    await db.execute(
        "DELETE FROM leave_requests WHERE user_id = 3 AND (start_time AT TIME ZONE 'Asia/Taipei')::date IN ($1, $2)",
        pg_date("2026-07-06"), pg_date("2026-07-07"),
    )

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "特別休假",
            "start_time": "2026-07-06T09:00:00+08:00",
            "end_time": "2026-07-07T18:00:00+08:00",
            "reason": "整天請假測試",
        },
    )
    assert create_res.status_code == 201
    request_id = create_res.json()["request"]["id"]

    review_res = await client.patch(
        f"/leave-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )
    assert review_res.status_code == 200

    for d in ("2026-07-06", "2026-07-07"):
        raw = await db.fetchrow("SELECT * FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d))
        assert raw is None, d  # v1.5：核准不再寫入 attendances

        resolved = await attendance_effective.resolve_one(3, d)
        assert resolved is not None, d
        assert resolved["effective_status"] == "on_leave"
        assert resolved["effective_work_hours"] == 8.0
        assert resolved["effective_punch_in_time"] is None
        assert resolved["effective_punch_out_time"] is None


async def test_weekend_not_treated_as_on_leave_even_if_within_range(client, db):
    """跨週末的請假核准：週六日不應被判定為 on_leave（非工作日，也沒有任何生效紀錄）。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    # 2026-07-10（週五）~ 2026-07-13（週一）。
    for d in ("2026-07-10", "2026-07-11", "2026-07-12", "2026-07-13"):
        await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(d))

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-07-10T09:00:00+08:00",
            "end_time": "2026-07-13T18:00:00+08:00",
            "reason": "跨週末測試",
        },
    )
    assert create_res.status_code == 201
    request_id = create_res.json()["request"]["id"]

    await client.patch(
        f"/leave-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )

    for d in ("2026-07-10", "2026-07-13"):
        resolved = await attendance_effective.resolve_one(3, d)
        assert resolved is not None and resolved["effective_status"] == "on_leave", d

    for d in ("2026-07-11", "2026-07-12"):
        resolved = await attendance_effective.resolve_one(3, d)
        assert resolved is None, d


async def test_partial_day_leave_does_not_touch_existing_attendance(client, db):
    """半天假（部分時段）核准後不觸碰當天既有出勤紀錄（v1.5 起核准結構性地不再
    寫入 attendances，這裡驗證原始列真的完全不變）。"""
    employee_token = await _login(client, "employee@demo.com", "Employee123!")
    manager_token = await _login(client, "manager@demo.com", "Manager123!")

    target_date = pg_date("2026-07-14")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date)
    await db.execute(
        "INSERT INTO attendances (user_id, punch_date, status) VALUES (3, $1, 'normal')", target_date
    )

    create_res = await client.post(
        "/leave-requests",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={
            "leave_type": "事假",
            "start_time": "2026-07-14T09:00:00+08:00",
            "end_time": "2026-07-14T13:00:00+08:00",
            "reason": "半天假測試",
        },
    )
    assert create_res.status_code == 201
    request_id = create_res.json()["request"]["id"]

    await client.patch(
        f"/leave-requests/{request_id}/review",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"action": "approve"},
    )

    row = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date
    )
    assert row["status"] == "normal"
