"""≒ Node 版 absentAutoMark.test.js。

v1.5：這支排程不再檢查已核准請假／待審申請（見 README「出勤資料純衍生」
技術決策）——只要該工作日完全沒有出勤列就補一筆原始 absent，不論背後有沒有
申請單。是否請假由 attendance_effective.py 於讀取時另外 join 判斷生效狀態。
"""
from datetime import datetime, timezone

from app.jobs.absent_auto_mark import run_absent_auto_mark
from app.services import attendance_effective
from app.utils.clock import set_virtual_now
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


async def test_approved_leave_covering_full_day_raw_absent_but_effective_on_leave(client, db):
    """v1.5：排程不再排除已核准請假的日期——原始列一樣補 absent，但生效狀態
    透過 attendance_effective 讀取時正確判定為 on_leave。"""
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-11"))
    await db.execute(
        """INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason, status)
           VALUES (3, '事假', '2026-08-11T01:00:00+00:00', '2026-08-11T10:00:00+00:00', 8, '請假', 'approved')"""
    )

    await run_absent_auto_mark()

    raw = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-11")
    )
    assert raw is not None
    assert raw["status"] == "absent"

    resolved = await attendance_effective.resolve_one(3, "2026-08-11")
    assert resolved["effective_status"] == "on_leave"


async def test_pending_punch_request_covering_day_raw_absent_and_effective_still_absent(client, db):
    """待審中的補打卡申請不影響排程也不影響生效狀態——核准前一律視為未處理的曠職。"""
    target_date = pg_date("2026-08-12")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date)
    # 2026-08-12 恰為種子資料 rn=8 已核准補打卡的示範日期，先清掉避免互相干擾。
    await db.execute("DELETE FROM punch_requests WHERE user_id = 3 AND target_date = $1", target_date)
    await db.execute(
        """INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, reason, status)
           VALUES (3, '2026-08-12', 'in', '2026-08-12T01:00:00+00:00', '補打卡', 'pending')"""
    )

    await run_absent_auto_mark()

    raw = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", pg_date("2026-08-12")
    )
    assert raw is not None
    assert raw["status"] == "absent"

    resolved = await attendance_effective.resolve_one(3, "2026-08-12")
    assert resolved["effective_status"] == "absent"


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


async def test_uses_virtual_today_not_real_current_date(client, db):
    """批次三 #19：判斷「今天」須用 get_virtual_now()，而非 SQL 的 CURRENT_DATE
    （資料庫伺服器的真實日期）。展示虛擬時鐘預設為 2026-08-24 09:00，此時 2026-08-24
    本身是「今天」尚未結束，不該被標記曠職；把虛擬時鐘撥到 2026-08-30 之後，
    2026-08-24（週一，工作日）就變成「過去」的日期，才應該被標記曠職。
    """
    target_date = pg_date("2026-08-24")
    await db.execute("DELETE FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date)

    await run_absent_auto_mark()
    still_empty = await db.fetchrow(
        "SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date
    )
    assert still_empty is None

    await set_virtual_now(datetime(2026, 8, 30, 1, 0, tzinfo=timezone.utc))
    await run_absent_auto_mark()

    check = await db.fetchrow("SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1", target_date)
    assert check is not None
    assert check["status"] == "absent"
