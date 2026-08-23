import { query } from '../config/db.js';
import { calculateWorkHours } from '../services/attendance.service.js';

const ATTENDANCE_COLUMNS = `
  id, user_id, to_char(punch_date, 'YYYY-MM-DD') AS punch_date,
  punch_in_time, punch_out_time, status, work_hours, created_at, updated_at
`;

function run(client, text, params) {
  return client ? client.query(text, params) : query(text, params);
}

export async function findByUserAndDate(userId, punchDate, { client } = {}) {
  const res = await run(
    client,
    `SELECT ${ATTENDANCE_COLUMNS} FROM attendances WHERE user_id = $1 AND punch_date = $2`,
    [userId, punchDate]
  );
  return res.rows[0] ?? null;
}

export async function findByUser(userId, { startDate, endDate, page = 1, pageSize = 20 } = {}) {
  const conditions = ['user_id = $1'];
  const params = [userId];

  if (startDate) {
    params.push(startDate);
    conditions.push(`punch_date >= $${params.length}`);
  }
  if (endDate) {
    params.push(endDate);
    conditions.push(`punch_date <= $${params.length}`);
  }

  const offset = (page - 1) * pageSize;
  params.push(pageSize, offset);

  const res = await query(
    `SELECT ${ATTENDANCE_COLUMNS}
     FROM attendances
     WHERE ${conditions.join(' AND ')}
     ORDER BY punch_date DESC
     LIMIT $${params.length - 1} OFFSET $${params.length}`,
    params
  );
  return res.rows;
}

export async function countByUser(userId, { startDate, endDate } = {}) {
  const conditions = ['user_id = $1'];
  const params = [userId];

  if (startDate) {
    params.push(startDate);
    conditions.push(`punch_date >= $${params.length}`);
  }
  if (endDate) {
    params.push(endDate);
    conditions.push(`punch_date <= $${params.length}`);
  }

  const res = await query(
    `SELECT COUNT(*)::int AS count FROM attendances WHERE ${conditions.join(' AND ')}`,
    params
  );
  return res.rows[0].count;
}

export async function findAll({ userId, departmentId } = {}) {
  const conditions = [];
  const params = [];

  if (userId) {
    params.push(userId);
    conditions.push(`a.user_id = $${params.length}`);
  }
  if (departmentId) {
    params.push(departmentId);
    conditions.push(`u.department_id = $${params.length}`);
  }

  const whereClause = conditions.length ? `WHERE ${conditions.join(' AND ')}` : '';

  const res = await query(
    `SELECT a.id, a.user_id, u.name AS user_name, u.department_id, d.name AS department_name,
            to_char(a.punch_date, 'YYYY-MM-DD') AS punch_date,
            a.punch_in_time, a.punch_out_time, a.status, a.work_hours
     FROM attendances a
     JOIN users u ON u.id = a.user_id
     LEFT JOIN departments d ON d.id = u.department_id
     ${whereClause}
     ORDER BY a.punch_date DESC, u.name ASC`,
    params
  );
  return res.rows;
}

/**
 * 單一入口負責寫入出勤紀錄（見 design 決策 7），requests-workflow 的補打卡核准複用此函式。
 *
 * 兩種行為由 `merge` 切換，刻意不共用同一段 SQL：
 *
 * - `merge: false`（預設，punchIn/punchOut 使用）：先查詢再依有無既有列決定 INSERT 或
 *   UPDATE，並由本函式內部以 calculateWorkHours() 計算 work_hours。若兩個並行請求同時
 *   通過各自的查詢，第二個 INSERT 會撞上 UNIQUE(user_id, punch_date) 拋出 23505，由
 *   errorHandler 轉譯為 409（見 design 決策 4，第二道防線）——這是刻意保留的行為：重複
 *   打卡必須被拒絕，不能被靜默覆蓋。
 * - `merge: true`（補打卡核准使用）：以 `INSERT ... ON CONFLICT DO UPDATE` 一次完成，
 *   時間欄位用 COALESCE(EXCLUDED.x, attendances.x) 保留未指定的既有值，`status` 與
 *   `work_hours` 由呼叫端已重算完成的值無條件覆蓋（不可 COALESCE，見 design 決策 1）。
 *   若沿用 merge:false 的邏輯，同一使用者同一天的第二次核准會因唯一約束衝突而 500 或
 *   （若改用 ON CONFLICT）靜默覆蓋掉打卡自己的防重複語意，兩者不可共用同一段 SQL。
 */
export async function upsertAttendance(
  { userId, punchDate, punchInTime, punchOutTime, status, workHours, merge = false },
  { client } = {}
) {
  if (merge) {
    const res = await run(
      client,
      `INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
       VALUES ($1, $2, $3, $4, $5, $6)
       ON CONFLICT (user_id, punch_date) DO UPDATE SET
         punch_in_time  = COALESCE(EXCLUDED.punch_in_time,  attendances.punch_in_time),
         punch_out_time = COALESCE(EXCLUDED.punch_out_time, attendances.punch_out_time),
         status         = EXCLUDED.status,
         work_hours     = EXCLUDED.work_hours,
         updated_at     = now()
       RETURNING ${ATTENDANCE_COLUMNS}`,
      [userId, punchDate, punchInTime, punchOutTime, status, workHours]
    );
    return res.rows[0];
  }

  const computedWorkHours = calculateWorkHours(punchInTime, punchOutTime);
  const existing = await run(
    client,
    `SELECT id FROM attendances WHERE user_id = $1 AND punch_date = $2`,
    [userId, punchDate]
  );

  if (existing.rows[0]) {
    const res = await run(
      client,
      `UPDATE attendances
       SET punch_in_time = $1, punch_out_time = $2, status = $3, work_hours = $4, updated_at = now()
       WHERE id = $5
       RETURNING ${ATTENDANCE_COLUMNS}`,
      [punchInTime, punchOutTime, status, computedWorkHours, existing.rows[0].id]
    );
    return res.rows[0];
  }

  const res = await run(
    client,
    `INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
     VALUES ($1, $2, $3, $4, $5, $6)
     RETURNING ${ATTENDANCE_COLUMNS}`,
    [userId, punchDate, punchInTime, punchOutTime, status, computedWorkHours]
  );
  return res.rows[0];
}
