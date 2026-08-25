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
#
# v1.5：不再排除「有已核准請假／待審申請涵蓋整天」的日期——attendances 只保存
# 原始打卡事實，是否請假、補打卡申請是否核准由 attendance_effective.py 於讀取時
# 另外 join 判斷生效狀態（見 README「出勤資料純衍生」技術決策）。這裡的原始事實
# 很單純：「這個工作日完全沒有任何出勤列」就補一筆 absent，不論背後有沒有申請單。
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
    ON CONFLICT (user_id, punch_date) DO NOTHING
"""


async def run_absent_auto_mark() -> int:
    """對每位使用者、每個工作日，若完全沒有出勤紀錄（不論請假／補打卡申請是否
    存在或核准），寫入一筆 status='absent' 的原始出勤紀錄。"""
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
