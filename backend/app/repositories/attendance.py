"""≒ Node 版 repositories/attendance.repository.js。"""
from app.config.db import query
from app.utils.pg_types import pg_date

ATTENDANCE_COLUMNS = """
  id, user_id, to_char(punch_date, 'YYYY-MM-DD') AS punch_date,
  punch_in_time, punch_out_time, status, work_hours, is_early_leave,
  original_punch_in_time, original_punch_out_time, created_at, updated_at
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


async def find_by_user(user_id: int, start_date=None, end_date=None, page: int = 1, page_size: int = 20) -> list[dict]:
    conditions = ["user_id = $1"]
    params: list = [user_id]

    if start_date:
        params.append(pg_date(start_date))
        conditions.append(f"punch_date >= ${len(params)}")
    if end_date:
        params.append(pg_date(end_date))
        conditions.append(f"punch_date <= ${len(params)}")

    offset = (page - 1) * page_size
    params.extend([page_size, offset])

    rows = await query(
        f"""SELECT {ATTENDANCE_COLUMNS}
            FROM attendances
            WHERE {' AND '.join(conditions)}
            ORDER BY punch_date DESC
            LIMIT ${len(params) - 1} OFFSET ${len(params)}""",
        *params,
    )
    return [dict(r) for r in rows]


async def count_by_user(user_id: int, start_date=None, end_date=None) -> int:
    conditions = ["user_id = $1"]
    params: list = [user_id]

    if start_date:
        params.append(pg_date(start_date))
        conditions.append(f"punch_date >= ${len(params)}")
    if end_date:
        params.append(pg_date(end_date))
        conditions.append(f"punch_date <= ${len(params)}")

    rows = await query(
        f"SELECT COUNT(*)::int AS count FROM attendances WHERE {' AND '.join(conditions)}", *params
    )
    return rows[0]["count"]


async def find_all(user_id=None, department_id=None, start_date=None, end_date=None) -> list[dict]:
    conditions = []
    params: list = []

    if user_id:
        params.append(user_id)
        conditions.append(f"a.user_id = ${len(params)}")
    if department_id:
        params.append(department_id)
        conditions.append(f"u.department_id = ${len(params)}")
    if start_date:
        params.append(pg_date(start_date))
        conditions.append(f"a.punch_date >= ${len(params)}")
    if end_date:
        params.append(pg_date(end_date))
        conditions.append(f"a.punch_date <= ${len(params)}")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    rows = await query(
        f"""SELECT a.id, a.user_id, u.employee_no, u.name AS user_name, u.department_id, d.name AS department_name,
                   to_char(a.punch_date, 'YYYY-MM-DD') AS punch_date,
                   a.punch_in_time, a.punch_out_time, a.status, a.work_hours, a.is_early_leave,
                   a.original_punch_in_time, a.original_punch_out_time
            FROM attendances a
            JOIN users u ON u.id = a.user_id
            LEFT JOIN departments d ON d.id = u.department_id
            {where_clause}
            ORDER BY a.punch_date DESC, u.name ASC""",
        *params,
    )
    return [dict(r) for r in rows]


async def find_changes(user_ids: list[int], start_date: str, end_date: str) -> list[dict]:
    """批次三 #18：出勤異動顯示——UNION 補打卡與請假兩張申請單，供前端依
    (user_id, 日期) 分組呈現「原始出勤狀態 + 相關申請單時間軸」。決策：不新增稽核表，
    因為目前沒有繞過申請單直接覆蓋 attendances 的路徑，每筆異動都能從這兩張申請表
    完整回推（見 Phase 0 偵查、README 技術決策）。
    """
    rows = await query(
        f"""
        SELECT 'punch_request' AS source, pr.id AS request_id, pr.user_id,
               to_char(pr.target_date, 'YYYY-MM-DD') AS start_date,
               to_char(pr.target_date, 'YYYY-MM-DD') AS end_date,
               pr.status, pr.created_at AS submitted_at, pr.reviewed_at, pr.review_note,
               reviewer.name AS reviewer_name,
               pr.type AS punch_type, pr.requested_in_time, pr.requested_out_time,
               NULL::text AS leave_type, NULL::numeric AS hours, pr.reason,
               NULL::timestamptz AS leave_start_time, NULL::timestamptz AS leave_end_time
        FROM punch_requests pr
        LEFT JOIN users reviewer ON reviewer.id = pr.reviewer_id
        WHERE pr.user_id = ANY($1::int[]) AND pr.target_date >= $2 AND pr.target_date <= $3

        UNION ALL

        SELECT 'leave_request' AS source, lr.id AS request_id, lr.user_id,
               to_char((lr.start_time AT TIME ZONE 'Asia/Taipei')::date, 'YYYY-MM-DD') AS start_date,
               to_char((lr.end_time AT TIME ZONE 'Asia/Taipei')::date, 'YYYY-MM-DD') AS end_date,
               lr.status, lr.created_at AS submitted_at, lr.reviewed_at, lr.review_note,
               reviewer.name AS reviewer_name,
               NULL::text AS punch_type, NULL::timestamptz AS requested_in_time, NULL::timestamptz AS requested_out_time,
               lr.leave_type, lr.hours, lr.reason,
               lr.start_time AS leave_start_time, lr.end_time AS leave_end_time
        FROM leave_requests lr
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
    merge: bool = False,
    conn=None,
) -> dict:
    """單一入口負責寫入出勤紀錄。merge=False（punchIn/punchOut）先查再 INSERT/UPDATE；
    merge=True（補打卡核准）用 INSERT ... ON CONFLICT DO UPDATE + COALESCE 保留未指定的既有時間欄位，
    status/work_hours/is_early_leave 無條件覆蓋（見 Node 版註解 design 決策 1、4）。

    `now` 由呼叫端傳入 get_virtual_now() 算出的值，明確寫入 created_at／updated_at，
    不倚賴資料庫端的 DEFAULT now() 或 updated_at 觸發器（兩者都不知道展示用虛擬時鐘的
    偏移量，見批次三 #19；attendances 的 updated_at 觸發器已在 migration 005 拆除）。

    v1.4：original_punch_in_time／original_punch_out_time 只在 merge=False（實際打卡）
    路徑寫入，值與當次寫入的 punch_in_time／punch_out_time 完全相同——這代表「真的有打卡」
    的原始時間。merge=True（補打卡核准覆蓋）路徑刻意不動這兩欄：ON CONFLICT 時不出現在
    SET 清單裡（保留既有值），首次寫入（沒有既有出勤列、直接由核准建立）則維持 NULL，
    因為那天根本沒有真正打過卡，沒有原始值可言。
    """
    punch_date_native = pg_date(punch_date)

    if merge:
        rows = await _run(
            conn,
            f"""INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours, is_early_leave, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $8)
                ON CONFLICT (user_id, punch_date) DO UPDATE SET
                  punch_in_time  = COALESCE(EXCLUDED.punch_in_time,  attendances.punch_in_time),
                  punch_out_time = COALESCE(EXCLUDED.punch_out_time, attendances.punch_out_time),
                  status         = EXCLUDED.status,
                  work_hours     = EXCLUDED.work_hours,
                  is_early_leave = EXCLUDED.is_early_leave,
                  updated_at     = $8
                RETURNING {ATTENDANCE_COLUMNS}""",
            user_id, punch_date_native, punch_in_time, punch_out_time, status, work_hours, is_early_leave, now,
        )
        return dict(rows[0])

    existing = await _run(conn, "SELECT id FROM attendances WHERE user_id = $1 AND punch_date = $2", user_id, punch_date_native)

    if existing:
        rows = await _run(
            conn,
            f"""UPDATE attendances
                SET punch_in_time = $1, punch_out_time = $2, status = $3, work_hours = $4, is_early_leave = $5,
                    original_punch_in_time = $1, original_punch_out_time = $2, updated_at = $6
                WHERE id = $7
                RETURNING {ATTENDANCE_COLUMNS}""",
            punch_in_time, punch_out_time, status, work_hours, is_early_leave, now, existing[0]["id"],
        )
        return dict(rows[0])

    rows = await _run(
        conn,
        f"""INSERT INTO attendances (
              user_id, punch_date, punch_in_time, punch_out_time, status, work_hours, is_early_leave,
              original_punch_in_time, original_punch_out_time, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $3, $4, $8, $8)
            RETURNING {ATTENDANCE_COLUMNS}""",
        user_id, punch_date_native, punch_in_time, punch_out_time, status, work_hours, is_early_leave, now,
    )
    return dict(rows[0])
