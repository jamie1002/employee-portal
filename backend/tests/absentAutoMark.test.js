import { describe, it, expect, beforeEach } from 'vitest';
import { runAbsentAutoMark } from '../src/jobs/absentAutoMark.js';
import { setupTestDb, testPool } from './helpers/db.js';

// 種子資料的 15 筆 2026 年國定假日，避免測試挑到的「近期平日」剛好撞上其中一天。
const SEEDED_HOLIDAYS = new Set([
  '2026-01-01', '2026-02-16', '2026-02-17', '2026-02-18', '2026-02-19',
  '2026-02-28', '2026-04-04', '2026-04-05', '2026-05-01', '2026-06-19',
  '2026-09-25', '2026-09-28', '2026-10-10', '2026-10-25', '2026-12-25',
]);

// 從「daysAgo 天前」往回找，直到找到一個非週末、非國定假日的日期，回傳 'YYYY-MM-DD'。
function pastWeekday(daysAgo) {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() - daysAgo);
  for (;;) {
    const dow = d.getUTCDay();
    const dateStr = d.toISOString().slice(0, 10);
    if (dow !== 0 && dow !== 6 && !SEEDED_HOLIDAYS.has(dateStr)) return dateStr;
    d.setUTCDate(d.getUTCDate() - 1);
  }
}

describe('曠職自動標記（absentAutoMark）', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('過去工作日完全沒有出勤紀錄 → 自動寫入一筆 status=absent', async () => {
    // daysAgo 須大於種子資料本身涵蓋的近 13 天出勤紀錄範圍，避免跟 employee 帳號既有的
    // 種子出勤紀錄同一天而互相干擾（見 db/seed/001_seed.sql 的「示範出勤紀錄」區塊）。
    const targetDate = pastWeekday(20);

    await runAbsentAutoMark();

    const check = await testPool.query(
      `SELECT status, punch_in_time, punch_out_time, work_hours
       FROM attendances WHERE user_id = 3 AND punch_date = $1`,
      [targetDate]
    );
    expect(check.rows).toHaveLength(1);
    expect(check.rows[0].status).toBe('absent');
    expect(check.rows[0].punch_in_time).toBeNull();
    expect(check.rows[0].punch_out_time).toBeNull();
    expect(check.rows[0].work_hours).toBeNull();
  });

  it('已核准請假涵蓋整天 → 不標記曠職', async () => {
    const targetDate = pastWeekday(21);
    await testPool.query(
      `INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason, status)
       VALUES (3, '事假', ($1::date + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei',
               ($1::date + TIME '18:00:00') AT TIME ZONE 'Asia/Taipei', 9, '請假', 'approved')`,
      [targetDate]
    );

    await runAbsentAutoMark();

    const check = await testPool.query(
      `SELECT COUNT(*)::int AS count FROM attendances WHERE user_id = 3 AND punch_date = $1`,
      [targetDate]
    );
    expect(check.rows[0].count).toBe(0);
  });

  it('有待審中的補打卡申請涵蓋該天 → 先不標記曠職（等審核結果）', async () => {
    const targetDate = pastWeekday(22);
    await testPool.query(
      `INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, reason, status)
       VALUES (3, $1, 'in', ($1::date + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei', '忘記打卡', 'pending')`,
      [targetDate]
    );

    await runAbsentAutoMark();

    const check = await testPool.query(
      `SELECT COUNT(*)::int AS count FROM attendances WHERE user_id = 3 AND punch_date = $1`,
      [targetDate]
    );
    expect(check.rows[0].count).toBe(0);
  });

  it('已有出勤紀錄（不論何種狀態）→ 不覆蓋既有紀錄', async () => {
    const targetDate = pastWeekday(23);
    await testPool.query(
      `INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
       VALUES (3, $1, ($1::date + TIME '09:05:00') AT TIME ZONE 'Asia/Taipei',
               ($1::date + TIME '18:05:00') AT TIME ZONE 'Asia/Taipei', 'normal', 8)`,
      [targetDate]
    );

    await runAbsentAutoMark();

    const check = await testPool.query(
      `SELECT status FROM attendances WHERE user_id = 3 AND punch_date = $1`,
      [targetDate]
    );
    expect(check.rows).toHaveLength(1);
    expect(check.rows[0].status).toBe('normal');
  });

  it('重複執行（冪等）→ 不會重複插入或報錯', async () => {
    await runAbsentAutoMark();
    const rowCount = await runAbsentAutoMark();
    expect(rowCount).toBe(0);
  });
});
