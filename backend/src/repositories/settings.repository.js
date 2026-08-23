import { query } from '../config/db.js';

/**
 * system_settings 恆為單列（id 固定為 1，見 db/migrations/001_init.sql 的 CHECK 約束）。
 * 支援傳入 client，供補打卡核准交易內讀取表定工時時使用同一連線。
 */
export async function getSettings({ client } = {}) {
  const executor = client ?? { query };
  const res = await executor.query(
    `SELECT id, work_start_time, work_end_time, grace_period_minutes, updated_at
     FROM system_settings WHERE id = 1`
  );
  return res.rows[0] ?? null;
}

export async function updateSettings({ work_start_time, work_end_time, grace_period_minutes }) {
  const res = await query(
    `UPDATE system_settings
     SET work_start_time = $1, work_end_time = $2, grace_period_minutes = $3, updated_at = now()
     WHERE id = 1
     RETURNING id, work_start_time, work_end_time, grace_period_minutes, updated_at`,
    [work_start_time, work_end_time, grace_period_minutes]
  );
  return res.rows[0] ?? null;
}
