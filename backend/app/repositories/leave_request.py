"""leave_requests 專屬查詢（≒ 補充通用 request.py 未涵蓋的查詢需求）。"""
from app.config.db import query
from app.utils.pg_types import pg_date


async def _run(conn, text, *params):
    if conn is not None:
        return await conn.fetch(text, *params)
    return await query(text, *params)


async def find_approved_intervals_for_date(
    user_id: int, punch_date: str, tz: str, conn=None
) -> list[tuple]:
    """v1.4 需求五.4：查詢某使用者在指定日期（該時區下的當地日曆日）有重疊的已核准請假
    區間，供 attendance.py 的 compute_expected_start()／compute_leave_hours_for_date()
    計算「當日應到班時間」與「當日已核准請假時數」使用。回傳原始 UTC 區間（未依日切分），
    供 compute_expected_start() 直接比較連續涵蓋範圍。
    """
    rows = await _run(
        conn,
        """SELECT start_time, end_time FROM leave_requests
           WHERE user_id = $1 AND status = 'approved'
             AND (start_time AT TIME ZONE $3)::date <= $2::date
             AND (end_time AT TIME ZONE $3)::date >= $2::date
           ORDER BY start_time""",
        user_id, pg_date(punch_date), tz,
    )
    return [(r["start_time"], r["end_time"]) for r in rows]
