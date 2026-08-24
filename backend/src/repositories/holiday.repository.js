import { query } from '../config/db.js';

export async function findAll() {
  const res = await query(
    `SELECT to_char(holiday_date, 'YYYY-MM-DD') AS holiday_date, name, created_at
     FROM holidays ORDER BY holiday_date ASC`
  );
  return res.rows;
}

/**
 * 回傳 [fromDate, toDate]（皆為 'YYYY-MM-DD'）範圍內的國定假日日期字串集合，
 * 供純函式（calculateLeaveHours 等）以 Set 型式使用，避免這些函式直接查資料庫。
 */
export async function findDatesInRange(fromDate, toDate, { client } = {}) {
  const executor = client ?? { query };
  const res = await executor.query(
    `SELECT to_char(holiday_date, 'YYYY-MM-DD') AS holiday_date
     FROM holidays WHERE holiday_date BETWEEN $1 AND $2`,
    [fromDate, toDate]
  );
  return res.rows.map((r) => r.holiday_date);
}

export async function exists(holidayDate, { client } = {}) {
  const executor = client ?? { query };
  const res = await executor.query('SELECT 1 FROM holidays WHERE holiday_date = $1', [holidayDate]);
  return res.rows.length > 0;
}

export async function create({ holiday_date, name }) {
  const res = await query(
    `INSERT INTO holidays (holiday_date, name) VALUES ($1, $2)
     RETURNING to_char(holiday_date, 'YYYY-MM-DD') AS holiday_date, name, created_at`,
    [holiday_date, name]
  );
  return res.rows[0];
}

export async function deleteByDate(holidayDate) {
  const res = await query('DELETE FROM holidays WHERE holiday_date = $1', [holidayDate]);
  return res.rowCount > 0;
}
