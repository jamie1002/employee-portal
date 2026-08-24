"""≒ Node 版 jobs/absentAutoMark.js。"""
from app.config.db import execute
from app.utils.clock import get_virtual_now
from app.utils.datetime_utils import get_business_date
from app.utils.logger import logger
from app.utils.pg_types import pg_date

# 只回溯 60 天，避免每次執行都全表掃描整個歷史。
LOOKBACK_DAYS = 60
CHECK_INTERVAL_SECONDS = 6 * 60 * 60

# 「今天」（$1）由呼叫端傳入虛擬時鐘算出的營業日，不得再用 SQL 的 CURRENT_DATE
# （那是資料庫伺服器的真實日期，展示時鐘往前調整後兩者會不一致，見批次三 #19）。
_SQL = f"""
    INSERT INTO attendances (user_id, punch_date, status)
    SELECT u.id, d::date, 'absent'
    FROM users u
    CROSS JOIN LATERAL generate_series(
      GREATEST(u.hire_date, $1::date - {LOOKBACK_DAYS})::timestamp,
      ($1::date - 1)::timestamp,
      interval '1 day'
    ) AS d
    WHERE EXTRACT(ISODOW FROM d) < 6
      AND NOT EXISTS (SELECT 1 FROM holidays h WHERE h.holiday_date = d::date)
      AND NOT EXISTS (
        SELECT 1 FROM attendances a WHERE a.user_id = u.id AND a.punch_date = d::date
      )
      AND NOT EXISTS (
        SELECT 1 FROM leave_requests lr
        WHERE lr.user_id = u.id AND lr.status = 'approved'
          AND lr.start_time < ((d::date + 1)::timestamp AT TIME ZONE 'Asia/Taipei')
          AND lr.end_time   > ((d::date)::timestamp AT TIME ZONE 'Asia/Taipei')
      )
      AND NOT EXISTS (
        SELECT 1 FROM punch_requests pr
        WHERE pr.user_id = u.id AND pr.status = 'pending' AND pr.target_date = d::date
      )
      AND NOT EXISTS (
        SELECT 1 FROM leave_requests lr2
        WHERE lr2.user_id = u.id AND lr2.status = 'pending'
          AND lr2.start_time < ((d::date + 1)::timestamp AT TIME ZONE 'Asia/Taipei')
          AND lr2.end_time   > ((d::date)::timestamp AT TIME ZONE 'Asia/Taipei')
      )
    ON CONFLICT (user_id, punch_date) DO NOTHING
"""


async def run_absent_auto_mark() -> int:
    """對每位使用者、每個工作日，若完全沒有出勤紀錄、沒有已核准請假涵蓋整天、
    也沒有待審中的補打卡或請假申請涵蓋整天，寫入一筆 status='absent' 的出勤紀錄。
    """
    today = pg_date(get_business_date(await get_virtual_now()))
    return await execute(_SQL, today)


async def run_absent_auto_mark_job() -> None:
    """供 APScheduler 呼叫的排程進入點：只記錄結果／錯誤，不向外拋出例外。"""
    try:
        count = await run_absent_auto_mark()
        if count > 0:
            logger.info(f"曠職自動標記完成，新增 {count} 筆紀錄")
    except Exception as err:  # noqa: BLE001
        logger.error("曠職自動標記失敗", err=str(err))
