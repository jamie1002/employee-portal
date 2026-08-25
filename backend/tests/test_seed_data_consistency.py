"""v1.4 需求六.3 / v1.5 純衍生模型與批 F：驗證展示種子資料本身不存在邏輯矛盾。

- 8/12 已核准的補上下班卡申請必須有審核者與審核時間（不可為空）；v1.5 起
  attendances 不再因核准而被覆寫，該日「生效」出勤（見 attendance_effective.py）
  必須與核准內容一致，即使當天完全沒有原始出勤列。
- 8/17 待審核的補上班卡申請當日，原始出勤紀錄應是「忘記打上班卡、中午才臨時
  補打、下班後被判遲到」的真實動線（符合「沒有上班卡就無法打下班卡」的系統
  規則），而不是憑空清空上班卡造成的矛盾狀態。
- 8/10 已駁回的病假申請必須有審核者、審核時間、駁回備註；當天出勤仍為遲到
  （病假被駁回、但人還是有來，只是比較晚）。
- 所有申請單的 created_at 必須早於 reviewed_at（v1.4 曾因漏指定 created_at
  落到真實牆鐘時間，出現「送出時間晚於審核時間」的矛盾）。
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
    assert request["created_at"] < request["reviewed_at"]

    target_date = request["target_date"].isoformat()
    resolved = await attendance_effective.resolve_one(3, target_date)
    assert resolved is not None
    assert resolved["effective_punch_in_time"] == request["requested_in_time"]
    assert resolved["effective_punch_out_time"] == request["requested_out_time"]
    assert resolved["effective_status"] == "normal"
    assert resolved["is_adjusted"] is True


async def test_pending_punch_request_day_reflects_real_late_arrival(db):
    """8/17：忘記打上班卡、中午才臨時打卡（14:20），下班後判定遲到；
    員工回頭申請把上班時間補正回實際到公司的時間，此時申請仍待審核，
    不影響生效值（is_adjusted 應為 False）。"""
    request = await db.fetchrow(
        "SELECT * FROM punch_requests WHERE user_id = 3 AND type = 'in' AND status = 'pending'"
    )
    assert request is not None
    assert request["created_at"] is not None

    attendance = await db.fetchrow(
        "SELECT * FROM attendances WHERE user_id = 3 AND punch_date = $1", request["target_date"]
    )
    assert attendance is not None
    assert attendance["punch_in_time"] is not None  # 有真的打卡，只是很晚
    assert attendance["status"] == "late"

    target_date = request["target_date"].isoformat()
    resolved = await attendance_effective.resolve_one(3, target_date)
    assert resolved["effective_status"] == "late"
    assert resolved["is_adjusted"] is False  # 待審核不影響生效值


async def test_rejected_leave_request_has_reviewer_and_attendance_still_late(db):
    """8/10：病假被駁回，仍須有審核者/審核時間/駁回備註；當天出勤不受駁回的
    請假影響，維持真實發生的遲到紀錄。"""
    request = await db.fetchrow(
        "SELECT * FROM leave_requests WHERE user_id = 3 AND leave_type = '病假' AND status = 'rejected'"
    )
    assert request is not None
    assert request["reviewer_id"] is not None
    assert request["reviewed_at"] is not None
    assert request["review_note"]
    assert request["created_at"] < request["reviewed_at"]

    row = await db.fetchrow(
        """SELECT a.status, a.punch_in_time FROM attendances a, leave_requests lr
           WHERE lr.id = $1 AND a.user_id = 3
             AND a.punch_date = (lr.start_time AT TIME ZONE 'Asia/Taipei')::date""",
        request["id"],
    )
    assert row is not None
    assert row["status"] == "late"
    assert row["punch_in_time"] is not None


async def test_all_reviewed_requests_created_before_reviewed(db):
    """v1.5 批 F：所有申請單一律明確指定 created_at，且必須早於 reviewed_at
    （不可再落到 DEFAULT now() 的真實牆鐘時間，那會產生時序倒置的矛盾）。"""
    for table in ("punch_requests", "leave_requests", "overtime_requests"):
        rows = await db.fetch(
            f"SELECT created_at, reviewed_at FROM {table} WHERE reviewed_at IS NOT NULL"
        )
        assert len(rows) > 0, table
        for row in rows:
            assert row["created_at"] < row["reviewed_at"], table


async def test_overtime_requests_have_all_three_statuses(db):
    statuses = {r["status"] for r in await db.fetch("SELECT DISTINCT status FROM overtime_requests WHERE user_id = 3")}
    assert statuses == {"pending", "approved", "rejected"}


async def test_admin_has_backfilled_attendance(db):
    count = await db.fetchrow(
        "SELECT COUNT(*) AS count FROM attendances WHERE user_id = 1 AND punch_date <= $1",
        pg_date("2026-08-23"),
    )
    assert count["count"] > 0
