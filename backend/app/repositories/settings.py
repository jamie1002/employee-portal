"""≒ Node 版 repositories/settings.repository.js。system_settings 恆為單列（id=1）。"""
from app.config.db import query
from app.utils.pg_types import pg_time


async def get_settings(conn=None) -> dict | None:
    text = """SELECT id, work_start_time, work_end_time, grace_period_minutes,
                     lunch_start_time, lunch_end_time, updated_at
              FROM system_settings WHERE id = 1"""
    if conn is not None:
        rows = await conn.fetch(text)
    else:
        rows = await query(text)
    return dict(rows[0]) if rows else None


async def update_settings(
    work_start_time: str,
    work_end_time: str,
    grace_period_minutes: int,
    lunch_start_time: str,
    lunch_end_time: str,
) -> dict | None:
    rows = await query(
        """UPDATE system_settings
           SET work_start_time = $1, work_end_time = $2, grace_period_minutes = $3,
               lunch_start_time = $4, lunch_end_time = $5, updated_at = now()
           WHERE id = 1
           RETURNING id, work_start_time, work_end_time, grace_period_minutes,
                     lunch_start_time, lunch_end_time, updated_at""",
        pg_time(work_start_time), pg_time(work_end_time), grace_period_minutes,
        pg_time(lunch_start_time), pg_time(lunch_end_time),
    )
    return dict(rows[0]) if rows else None
