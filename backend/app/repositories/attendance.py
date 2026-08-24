"""≒ Node 版 repositories/attendance.repository.js。"""
from app.config.db import query
from app.utils.pg_types import pg_date

ATTENDANCE_COLUMNS = """
  id, user_id, to_char(punch_date, 'YYYY-MM-DD') AS punch_date,
  punch_in_time, punch_out_time, status, work_hours, created_at, updated_at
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


async def find_all(user_id=None, department_id=None) -> list[dict]:
    conditions = []
    params: list = []

    if user_id:
        params.append(user_id)
        conditions.append(f"a.user_id = ${len(params)}")
    if department_id:
        params.append(department_id)
        conditions.append(f"u.department_id = ${len(params)}")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    rows = await query(
        f"""SELECT a.id, a.user_id, u.name AS user_name, u.department_id, d.name AS department_name,
                   to_char(a.punch_date, 'YYYY-MM-DD') AS punch_date,
                   a.punch_in_time, a.punch_out_time, a.status, a.work_hours
            FROM attendances a
            JOIN users u ON u.id = a.user_id
            LEFT JOIN departments d ON d.id = u.department_id
            {where_clause}
            ORDER BY a.punch_date DESC, u.name ASC""",
        *params,
    )
    return [dict(r) for r in rows]


async def upsert_attendance(
    user_id: int,
    punch_date: str,
    punch_in_time,
    punch_out_time,
    status: str,
    work_hours,
    merge: bool = False,
    conn=None,
) -> dict:
    """單一入口負責寫入出勤紀錄。merge=False（punchIn/punchOut）先查再 INSERT/UPDATE；
    merge=True（補打卡核准）用 INSERT ... ON CONFLICT DO UPDATE + COALESCE 保留未指定的既有時間欄位，
    status/work_hours 無條件覆蓋（見 Node 版註解 design 決策 1、4）。
    """
    punch_date_native = pg_date(punch_date)

    if merge:
        rows = await _run(
            conn,
            f"""INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (user_id, punch_date) DO UPDATE SET
                  punch_in_time  = COALESCE(EXCLUDED.punch_in_time,  attendances.punch_in_time),
                  punch_out_time = COALESCE(EXCLUDED.punch_out_time, attendances.punch_out_time),
                  status         = EXCLUDED.status,
                  work_hours     = EXCLUDED.work_hours,
                  updated_at     = now()
                RETURNING {ATTENDANCE_COLUMNS}""",
            user_id, punch_date_native, punch_in_time, punch_out_time, status, work_hours,
        )
        return dict(rows[0])

    existing = await _run(conn, "SELECT id FROM attendances WHERE user_id = $1 AND punch_date = $2", user_id, punch_date_native)

    if existing:
        rows = await _run(
            conn,
            f"""UPDATE attendances
                SET punch_in_time = $1, punch_out_time = $2, status = $3, work_hours = $4, updated_at = now()
                WHERE id = $5
                RETURNING {ATTENDANCE_COLUMNS}""",
            punch_in_time, punch_out_time, status, work_hours, existing[0]["id"],
        )
        return dict(rows[0])

    rows = await _run(
        conn,
        f"""INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING {ATTENDANCE_COLUMNS}""",
        user_id, punch_date_native, punch_in_time, punch_out_time, status, work_hours,
    )
    return dict(rows[0])
