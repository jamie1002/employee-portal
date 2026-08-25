"""v1.4 需求六.3 / v1.5 純衍生模型：驗證展示種子資料本身不存在邏輯矛盾。

- 8/12 已核准的補上下班卡申請必須有審核者與審核時間（不可為空）；v1.5 起
  attendances 不再因核准而被覆寫，該日「生效」出勤（見 attendance_effective.py）
  必須與核准內容一致，即使當天完全沒有原始出勤列。
- 8/17 待審核的補上班卡申請當日，原始出勤紀錄不應存在正常的上班打卡紀錄。
- 管理者帳號（user_id=1）應有回填的歷史出勤紀錄（見需求六.2）。
"""
from app.services import attendance_effective
from app.utils.pg_types import pg_date


async def test_approved_punch_request_has_reviewer_and_effective_attendance_matches(db):
    request = await db.fetchrow(
        "SELECT * FROM punch_requests WHERE user_id = 3 AND type = 'both' AND status = 'approved'"
    )
    assert request is not None
    assert request["reviewer_id"] is not None
    assert request["reviewed_at"] is not None
    assert request["review_note"]

    target_date = request["target_date"].isoformat()
    resolved = await attendance_effective.resolve_one(3, target_date)
    assert resolved is not None
    assert resolved["effective_punch_in_time"] == request["requested_in_time"]
    assert resolved["effective_punch_out_time"] == request["requested_out_time"]
    assert resolved["effective_status"] == "normal"
    assert resolved["is_adjusted"] is True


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
    assert attendance["status"] == "absent"


async def test_admin_has_backfilled_attendance(db):
    count = await db.fetchrow(
        "SELECT COUNT(*) AS count FROM attendances WHERE user_id = 1 AND punch_date <= $1",
        pg_date("2026-08-23"),
    )
    assert count["count"] > 0
