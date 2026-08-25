"""v1.4 需求六.3：驗證展示種子資料本身不存在邏輯矛盾。

- 8/12 已核准的補上下班卡申請必須有審核者與審核時間（不可為空），且對應日期的
  出勤紀錄必須與核准內容一致，original_* 應為 NULL（當天真的沒打卡）。
- 8/17 待審核的補上班卡申請當日，出勤紀錄不應存在正常的上班打卡紀錄。
- 管理者帳號（user_id=1）應有回填的歷史出勤紀錄（見需求六.2）。
"""
from app.utils.pg_types import pg_date


async def test_approved_punch_request_has_reviewer_and_matches_attendance(db):
    request = await db.fetchrow(
        "SELECT * FROM punch_requests WHERE user_id = 3 AND type = 'both' AND status = 'approved'"
    )
    assert request is not None
    assert request["reviewer_id"] is not None
    assert request["reviewed_at"] is not None
    assert request["review_note"]

    attendance = await db.fetchrow(
        "SELECT * FROM attendances WHERE user_id = 3 AND punch_date = $1", request["target_date"]
    )
    assert attendance is not None
    assert attendance["punch_in_time"] == request["requested_in_time"]
    assert attendance["punch_out_time"] == request["requested_out_time"]
    assert attendance["status"] == "normal"
    assert attendance["original_punch_in_time"] is None
    assert attendance["original_punch_out_time"] is None


async def test_pending_punch_request_day_has_no_normal_punch_in(db):
    request = await db.fetchrow(
        "SELECT * FROM punch_requests WHERE user_id = 3 AND type = 'in' AND status = 'pending'"
    )
    assert request is not None

    attendance = await db.fetchrow(
        "SELECT * FROM attendances WHERE user_id = 3 AND punch_date = $1", request["target_date"]
    )
    assert attendance is not None
    assert attendance["punch_in_time"] is None
    assert attendance["original_punch_in_time"] is None
    assert attendance["status"] == "absent"


async def test_admin_has_backfilled_attendance(db):
    count = await db.fetchrow(
        "SELECT COUNT(*) AS count FROM attendances WHERE user_id = 1 AND punch_date <= $1",
        pg_date("2026-08-23"),
    )
    assert count["count"] > 0
