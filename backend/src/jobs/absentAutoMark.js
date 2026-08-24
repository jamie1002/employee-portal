import { query } from '../config/db.js';
import { logger } from '../utils/logger.js';

// 只回溯 60 天，避免每次執行都全表掃描整個歷史（demo/中小型系統規模已足夠，
// 見 design 決策：曠職自動標記只回溯 60 天）。
const LOOKBACK_DAYS = 60;
const CHECK_INTERVAL_MS = 6 * 60 * 60 * 1000;

/**
 * 對每位使用者、每個工作日（週一至週五、不在 holidays 表），若該日完全沒有出勤紀錄、
 * 沒有已核准請假涵蓋整天、也沒有待審中的補打卡或請假申請涵蓋整天，寫入一筆
 * status='absent' 的出勤紀錄。之後補打卡／請假申請核准時，既有的
 * ON CONFLICT DO UPDATE 覆蓋邏輯會直接把這筆 absent 蓋成 normal/late，兩者天然相容
 * （見 punchRequest.service.js 的 onApprove，這裡完全不用改動那段邏輯）。
 *
 * 用單一 SQL 一次處理全部使用者，而非逐人逐日在 JS 迴圈裡查詢，避免 N+1。
 * 日期邊界一律用 AT TIME ZONE 'Asia/Taipei' 換算（見 SPEC.md §5.1「存 UTC、算用台北」），
 * 跟 seed SQL／時段重疊判斷同一套寫法。
 */
export async function runAbsentAutoMark() {
  const res = await query(`
    INSERT INTO attendances (user_id, punch_date, status)
    SELECT u.id, d::date, 'absent'
    FROM users u
    CROSS JOIN LATERAL generate_series(
      GREATEST(u.hire_date, CURRENT_DATE - ${LOOKBACK_DAYS})::timestamp,
      (CURRENT_DATE - 1)::timestamp,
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
  `);
  return res.rowCount;
}

export function scheduleAbsentAutoMark() {
  async function run() {
    try {
      const count = await runAbsentAutoMark();
      if (count > 0) {
        logger.info(`曠職自動標記完成，新增 ${count} 筆紀錄`);
      }
    } catch (err) {
      logger.error({ err }, '曠職自動標記失敗');
    }
  }

  run();
  return setInterval(run, CHECK_INTERVAL_MS);
}
