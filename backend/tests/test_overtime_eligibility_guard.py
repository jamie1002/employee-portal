"""v1.5 需求：加班申請起算點防呆——
① 當天有待審核的請假或補打卡申請時，須先完成審核才能申請加班；
② 起始時間不得早於當天生效出勤算出的 overtime_eligible_start。
"""
from datetime import datetime, timezone

from app.utils.clock import set_virtual_now
from app.utils.pg_types import pg_date

PUNCH_DATE = "2026-08-25"  # 週二，展示視窗內


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_overtime_before_eligible_start_returns_400(client, db):
    """09:05 上班、18:15 下班（無請假）→ overtime_eligible_start = 18:35。
    18:20 申請加班應被擋下。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(PUNCH_DATE))

    await set_virtual_now(datetime(2026, 8, 25, 1, 5, tzinfo=timezone.utc))  # 台北 09:05
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    await set_virtual_now(datetime(2026, 8, 25, 10, 15, tzinfo=timezone.utc))  # 台北 18:15
    await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})

    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "start_time": f"{PUNCH_DATE}T18:20:00+08:00",
            "end_time": f"{PUNCH_DATE}T19:00:00+08:00",
            "reason": "加班",
        },
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "OVERTIME_STARTS_TOO_EARLY"


async def test_overtime_at_or_after_eligible_start_succeeds(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(PUNCH_DATE))

    await set_virtual_now(datetime(2026, 8, 25, 1, 5, tzinfo=timezone.utc))  # 台北 09:05
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})
    await set_virtual_now(datetime(2026, 8, 25, 10, 15, tzinfo=timezone.utc))  # 台北 18:15
    await client.post("/attendance/punch-out", headers={"Authorization": f"Bearer {token}"})

    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "start_time": f"{PUNCH_DATE}T18:35:00+08:00",
            "end_time": f"{PUNCH_DATE}T19:30:00+08:00",
            "reason": "加班",
        },
    )
    assert res.status_code == 201


async def test_overtime_blocked_by_pending_leave_request(client, db):
    """當天有待審核的請假申請時，須先完成審核，不能直接申請加班。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    await db.execute("DELETE FROM leave_requests WHERE user_id = 3 AND start_time::date = $1", pg_date(PUNCH_DATE))
    await db.execute(
        """INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason, status)
           VALUES (3, '事假', $1, $2, 3, '測試', 'pending')""",
        datetime(2026, 8, 25, 1, 0, tzinfo=timezone.utc),
        datetime(2026, 8, 25, 4, 0, tzinfo=timezone.utc),
    )

    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "start_time": f"{PUNCH_DATE}T20:00:00+08:00",
            "end_time": f"{PUNCH_DATE}T21:00:00+08:00",
            "reason": "加班",
        },
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "PENDING_REQUEST_BLOCKS_OVERTIME"


async def test_overtime_blocked_by_pending_punch_request(client, db):
    token = await _login(client, "employee@demo.com", "Employee123!")
    await db.execute("DELETE FROM punch_requests WHERE user_id = 3 AND target_date = $1", pg_date(PUNCH_DATE))
    await db.execute(
        """INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, reason, status)
           VALUES (3, $1, 'in', $2, '補打卡', 'pending')""",
        pg_date(PUNCH_DATE),
        datetime(2026, 8, 25, 1, 0, tzinfo=timezone.utc),
    )

    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "start_time": f"{PUNCH_DATE}T20:00:00+08:00",
            "end_time": f"{PUNCH_DATE}T21:00:00+08:00",
            "reason": "加班",
        },
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "PENDING_REQUEST_BLOCKS_OVERTIME"


async def test_overtime_eligible_start_floored_on_non_workday(client, db):
    """v1.6 修正：假日出勤打卡帶秒數（08:56:37）時，非工作日的
    compute_overtime_eligible_start() 原本直接回傳未截斷的值，導致申請
    08:56（已由前端／schema 截斷至分鐘）開始的加班會被自己的防呆擋下並顯示
    「加班最早可從 08:56 開始申請」這種自相矛盾的訊息。截斷至分鐘後應可正常送出。
    """
    holiday_date = "2026-08-29"  # 週六
    token = await _login(client, "employee@demo.com", "Employee123!")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(holiday_date))

    await set_virtual_now(datetime(2026, 8, 29, 0, 56, 37, tzinfo=timezone.utc))  # 台北 08:56:37
    await client.post("/attendance/punch-in", headers={"Authorization": f"Bearer {token}"})

    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "start_time": f"{holiday_date}T08:56:00+08:00",
            "end_time": f"{holiday_date}T10:56:00+08:00",
            "reason": "假日支援",
        },
    )
    assert res.status_code == 201


async def test_overtime_not_blocked_when_no_attendance_record(client, db):
    """完全沒有出勤紀錄的日子不擋（可能是主管補登，或該日尚未有任何紀錄）。"""
    token = await _login(client, "employee@demo.com", "Employee123!")
    no_data_date = "2026-03-02"  # 週一，種子與回填範圍之外
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date(no_data_date))
    await db.execute("DELETE FROM punch_requests WHERE user_id = 3 AND target_date = $1", pg_date(no_data_date))
    await db.execute(
        "DELETE FROM leave_requests WHERE user_id = 3 AND (start_time::date = $1 OR end_time::date = $1)",
        pg_date(no_data_date),
    )

    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "start_time": f"{no_data_date}T09:00:00+08:00",
            "end_time": f"{no_data_date}T10:00:00+08:00",
            "reason": "假日支援",
        },
    )
    assert res.status_code == 201
