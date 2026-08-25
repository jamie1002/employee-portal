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


async def find_approved_intervals_in_range(
    user_ids: list[int], start_date: str, end_date: str, tz: str
) -> list[dict]:
    """v1.5：批次查詢多位使用者在指定區間內（依當地日曆日判斷重疊）已核准的請假
    區間，供 attendance_effective.py 一次算出所有相關日期的 expected_start／
    請假時數／整天請假判定，不逐人逐日查詢。回傳原始 UTC 區間，交由呼叫端
    以 calculate_leave_hours_by_day() 等既有純函式依日展開。
    """
    if not user_ids:
        return []
    rows = await query(
        """SELECT user_id, leave_type, start_time, end_time FROM leave_requests
           WHERE user_id = ANY($1::int[]) AND status = 'approved'
             AND (start_time AT TIME ZONE $4)::date <= $3::date
             AND (end_time AT TIME ZONE $4)::date >= $2::date
           ORDER BY start_time""",
        user_ids, pg_date(start_date), pg_date(end_date), tz,
    )
    return [dict(r) for r in rows]


async def find_any_status_intervals_in_range(
    user_ids: list[int], start_date: str, end_date: str, tz: str
) -> list[dict]:
    """v1.6：批次查詢多位使用者在指定區間內**不論狀態**的請假申請區間，供
    attendance_effective.py 標記「當天是否有異動申請」（`has_changes`）使用——
    待審核、已駁回的申請單同樣代表「這天不是單純的原始出勤」，不能只看已核准
    （對照 find_approved_intervals_in_range()，那個仍只給已核准的生效值計算用）。
    """
    if not user_ids:
        return []
    rows = await query(
        """SELECT user_id, start_time, end_time FROM leave_requests
           WHERE user_id = ANY($1::int[])
             AND (start_time AT TIME ZONE $4)::date <= $3::date
             AND (end_time AT TIME ZONE $4)::date >= $2::date
           ORDER BY start_time""",
        user_ids, pg_date(start_date), pg_date(end_date), tz,
    )
    return [dict(r) for r in rows]
