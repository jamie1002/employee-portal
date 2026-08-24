"""≒ Node 版 repositories/holiday.repository.js。"""
from app.config.db import execute, query
from app.utils.pg_types import pg_date


async def _run(conn, text, *params):
    if conn is not None:
        return await conn.fetch(text, *params)
    return await query(text, *params)


async def find_all() -> list[dict]:
    rows = await query(
        """SELECT to_char(holiday_date, 'YYYY-MM-DD') AS holiday_date, name, created_at
           FROM holidays ORDER BY holiday_date ASC"""
    )
    return [dict(r) for r in rows]


async def find_dates_in_range(from_date: str, to_date: str, conn=None) -> list[str]:
    """回傳範圍內的國定假日日期字串清單，供純函式（如 calculate_leave_hours）以 set 使用。"""
    rows = await _run(
        conn,
        """SELECT to_char(holiday_date, 'YYYY-MM-DD') AS holiday_date
           FROM holidays WHERE holiday_date BETWEEN $1 AND $2""",
        pg_date(from_date), pg_date(to_date),
    )
    return [r["holiday_date"] for r in rows]


async def exists(holiday_date: str, conn=None) -> bool:
    rows = await _run(conn, "SELECT 1 FROM holidays WHERE holiday_date = $1", pg_date(holiday_date))
    return len(rows) > 0


async def create(holiday_date: str, name: str) -> dict:
    rows = await query(
        """INSERT INTO holidays (holiday_date, name) VALUES ($1, $2)
           RETURNING to_char(holiday_date, 'YYYY-MM-DD') AS holiday_date, name, created_at""",
        pg_date(holiday_date), name,
    )
    return dict(rows[0])


async def delete_by_date(holiday_date: str) -> bool:
    return await execute("DELETE FROM holidays WHERE holiday_date = $1", pg_date(holiday_date)) > 0
