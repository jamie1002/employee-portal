"""≒ Node 版 absentAutoMark.test.js。"""
from app.jobs.absent_auto_mark import run_absent_auto_mark
from app.utils.pg_types import pg_date


async def test_past_workday_with_no_attendance_marked_absent(client, db):
    # 2026-07-13（週一）明確在種子資料的「近兩週」範圍之外，且不在假日清單內，
    # 60 天回溯視窗必然涵蓋，確保這天完全沒有既有出勤紀錄可供比對。
    target_date = pg_date("2026-07-13")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date)

    count = await run_absent_auto_mark()
    assert count > 0

    check = await db.fetchrow("SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date)
    assert check is not None
    assert check["status"] == "absent"


async def test_approved_leave_covering_full_day_not_marked_absent(client, db):
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-11"))
    await db.execute(
        """INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason, status)
           VALUES (3, '事假', '2026-08-11T01:00:00+00:00', '2026-08-11T10:00:00+00:00', 8, '請假', 'approved')"""
    )

    await run_absent_auto_mark()

    check = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-11")
    )
    assert check is None


async def test_pending_punch_request_covering_day_not_yet_marked_absent(client, db):
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-12"))
    await db.execute(
        """INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, reason, status)
           VALUES (3, '2026-08-12', 'in', '2026-08-12T01:00:00+00:00', '補打卡', 'pending')"""
    )

    await run_absent_auto_mark()

    check = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-12")
    )
    assert check is None


async def test_existing_record_not_overwritten(client, db):
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-13"))
    await db.execute(
        "INSERT INTO attendances (user_id, punch_date, status) VALUES (3, $1, 'normal')", pg_date("2026-08-13")
    )

    await run_absent_auto_mark()

    check = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-13")
    )
    assert check["status"] == "normal"


async def test_idempotent_rerun_does_not_error_or_duplicate(client, db):
    first_count = await run_absent_auto_mark()
    second_count = await run_absent_auto_mark()
    assert second_count == 0
    assert first_count >= 0
