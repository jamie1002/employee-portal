"""punch_requests 專屬查詢（≒ 補充通用 request.py 未涵蓋的查詢需求）。"""
from app.config.db import query
from app.utils.pg_types import pg_date


async def find_approved_in_range(user_ids: list[int], start_date: str, end_date: str) -> list[dict]:
    """v1.5：查詢多位使用者在指定區間內已核准的補打卡申請，供
    attendance_effective.py 合併出「生效」上下班時間使用。一次批次撈取，
    不逐日逐人查詢。
    """
    if not user_ids:
        return []
    rows = await query(
        """SELECT user_id, to_char(target_date, 'YYYY-MM-DD') AS target_date,
                  type, requested_in_time, requested_out_time
           FROM punch_requests
           WHERE user_id = ANY($1::int[]) AND status = 'approved'
             AND target_date >= $2 AND target_date <= $3""",
        user_ids, pg_date(start_date), pg_date(end_date),
    )
    return [dict(r) for r in rows]


async def find_target_dates_in_range(user_ids: list[int], start_date: str, end_date: str) -> list[dict]:
    """v1.6：查詢多位使用者在指定區間內**不論狀態**的補打卡申請目標日期，供
    attendance_effective.py 標記「當天是否有異動申請」（`has_changes`）使用——
    待審核、已駁回的申請單同樣代表「這天不是單純的原始出勤」，不能只看已核准。
    """
    if not user_ids:
        return []
    rows = await query(
        """SELECT user_id, to_char(target_date, 'YYYY-MM-DD') AS target_date
           FROM punch_requests
           WHERE user_id = ANY($1::int[]) AND target_date >= $2 AND target_date <= $3""",
        user_ids, pg_date(start_date), pg_date(end_date),
    )
    return [dict(r) for r in rows]
