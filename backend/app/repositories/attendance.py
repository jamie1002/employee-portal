"""≒ Node 版 repositories/attendance.repository.js。

v1.5：attendances 只保存原始打卡事實，不再被補打卡核准覆蓋（見 README「出勤資料
純衍生」技術決策）。異動後的生效值改由 app/services/attendance_effective.py
於讀取時 join 已核准申請單即時算出，這裡的查詢結果一律是原始值。
"""
from app.config.db import query
from app.utils.pg_types import pg_date

ATTENDANCE_COLUMNS = """
  id, user_id, to_char(punch_date, 'YYYY-MM-DD') AS punch_date,
  punch_in_time, punch_out_time, status, work_hours, is_early_leave, note, created_at, updated_at
"""


async def _run(conn, text, *params):
    if conn is not None:
        return await conn.fetch(text, *params)
    return await query(text, *params)


async def find_by_user_and_date(user_id: int, punch_date: str, conn=None) -> dict | None:
    rows = await _run(
        conn,
        f"SELECT {ATTENDANCE_COLUMNS} FROM attendances WHERE user_id = $1 AND punch_date = $2",
        user_id,
        pg_date(punch_date),
    )
    return dict(rows[0]) if rows else None


async def find_by_users_in_range(user_ids: list[int], start_date: str, end_date: str) -> list[dict]:
    """供 attendance_effective.py 批次解析生效值使用：一次撈回多位使用者在
    指定區間內的全部原始出勤列，不分頁（分頁改在應用層做，見 README 技術決策）。
    """
    if not user_ids:
        return []
    rows = await query(
        f"""SELECT {ATTENDANCE_COLUMNS} FROM attendances
            WHERE user_id = ANY($1::int[]) AND punch_date >= $2 AND punch_date <= $3""",
        user_ids, pg_date(start_date), pg_date(end_date),
    )
    return [dict(r) for r in rows]


async def find_changes(user_ids: list[int], start_date: str, end_date: str) -> list[dict]:
    """批次三 #18：出勤異動顯示——UNION 補打卡與請假兩張申請單，供前端依
    (user_id, 日期) 分組呈現「原始出勤狀態 + 相關申請單時間軸」。決策：不新增稽核表，
    因為目前沒有繞過申請單直接覆蓋 attendances 的路徑，每筆異動都能從這兩張申請表
    完整回推（見 Phase 0 偵查、README 技術決策）。

    v1.5：加入申請人的 employee_no／user_name／department_name，供批 E 的
    attendance-changes 匯出類型使用（原本只給前端「顯示異動」用，不需要這些欄位）。
    """
    rows = await query(
        f"""
        SELECT 'punch_request' AS source, pr.id AS request_id, pr.user_id,
               applicant.employee_no, applicant.name AS user_name, d.name AS department_name,
               to_char(pr.target_date, 'YYYY-MM-DD') AS start_date,
               to_char(pr.target_date, 'YYYY-MM-DD') AS end_date,
               pr.status, pr.created_at AS submitted_at, pr.reviewed_at, pr.review_note,
               reviewer.name AS reviewer_name,
               pr.type AS punch_type, pr.requested_in_time, pr.requested_out_time,
               NULL::text AS leave_type, NULL::numeric AS hours, pr.reason,
               NULL::timestamptz AS leave_start_time, NULL::timestamptz AS leave_end_time
        FROM punch_requests pr
        JOIN users applicant ON applicant.id = pr.user_id
        LEFT JOIN departments d ON d.id = applicant.department_id
        LEFT JOIN users reviewer ON reviewer.id = pr.reviewer_id
        WHERE pr.user_id = ANY($1::int[]) AND pr.target_date >= $2 AND pr.target_date <= $3

        UNION ALL

        SELECT 'leave_request' AS source, lr.id AS request_id, lr.user_id,
               applicant.employee_no, applicant.name AS user_name, d.name AS department_name,
               to_char((lr.start_time AT TIME ZONE 'Asia/Taipei')::date, 'YYYY-MM-DD') AS start_date,
               to_char((lr.end_time AT TIME ZONE 'Asia/Taipei')::date, 'YYYY-MM-DD') AS end_date,
               lr.status, lr.created_at AS submitted_at, lr.reviewed_at, lr.review_note,
               reviewer.name AS reviewer_name,
               NULL::text AS punch_type, NULL::timestamptz AS requested_in_time, NULL::timestamptz AS requested_out_time,
               lr.leave_type, lr.hours, lr.reason,
               lr.start_time AS leave_start_time, lr.end_time AS leave_end_time
        FROM leave_requests lr
        JOIN users applicant ON applicant.id = lr.user_id
        LEFT JOIN departments d ON d.id = applicant.department_id
        LEFT JOIN users reviewer ON reviewer.id = lr.reviewer_id
        WHERE lr.user_id = ANY($1::int[])
          AND (lr.start_time AT TIME ZONE 'Asia/Taipei')::date <= $3
          AND (lr.end_time AT TIME ZONE 'Asia/Taipei')::date >= $2

        ORDER BY submitted_at DESC
        """,
        user_ids, pg_date(start_date), pg_date(end_date),
    )
    return [dict(r) for r in rows]


async def upsert_attendance(
    user_id: int,
    punch_date: str,
    punch_in_time,
    punch_out_time,
    status: str,
    work_hours,
    now,
    is_early_leave: bool = False,
    conn=None,
) -> dict:
    """單一入口負責寫入「實際打卡」這件原始事實（punch_in()／punch_out() 專用）。
    v1.5 起補打卡與請假核准都不再呼叫這裡——核准只更新申請單本身，出勤紀錄的
    生效值一律由 attendance_effective.py 於讀取時 join 算出（見 README「出勤資料
    純衍生」技術決策）。因此這裡不再需要 v1.4 的 merge/ON CONFLICT DO UPDATE 分支，
    也不再有 original_punch_*：這個函式寫入的本來就是原始值。

    `now` 由呼叫端傳入 get_virtual_now() 算出的值，明確寫入 created_at／updated_at，
    不倚賴資料庫端的 DEFAULT now() 或 updated_at 觸發器（兩者都不知道展示用虛擬時鐘的
    偏移量，見批次三 #19；attendances 的 updated_at 觸發器已在 migration 005 拆除）。
    """
    punch_date_native = pg_date(punch_date)
    existing = await _run(conn, "SELECT id FROM attendances WHERE user_id = $1 AND punch_date = $2", user_id, punch_date_native)

    if existing:
        rows = await _run(
            conn,
            f"""UPDATE attendances
                SET punch_in_time = $1, punch_out_time = $2, status = $3, work_hours = $4, is_early_leave = $5,
                    updated_at = $6
                WHERE id = $7
                RETURNING {ATTENDANCE_COLUMNS}""",
            punch_in_time, punch_out_time, status, work_hours, is_early_leave, now, existing[0]["id"],
        )
        return dict(rows[0])

    rows = await _run(
        conn,
        f"""INSERT INTO attendances (
              user_id, punch_date, punch_in_time, punch_out_time, status, work_hours, is_early_leave,
              created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $8)
            RETURNING {ATTENDANCE_COLUMNS}""",
        user_id, punch_date_native, punch_in_time, punch_out_time, status, work_hours, is_early_leave, now,
    )
    return dict(rows[0])


async def set_note(user_id: int, punch_date: str, note: str, now) -> dict | None:
    """寫入當日出勤備註（v1.6，見 attendance.py 的 mark_today_note()）。備註依附在
    當日的原始出勤列上，尚未打上班卡（沒有出勤列）時回傳 None，呼叫端據此回 400。
    """
    rows = await query(
        f"""UPDATE attendances SET note = $1, updated_at = $2
            WHERE user_id = $3 AND punch_date = $4
            RETURNING {ATTENDANCE_COLUMNS}""",
        note, now, user_id, pg_date(punch_date),
    )
    return dict(rows[0]) if rows else None
