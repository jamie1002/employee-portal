import { query } from '../config/db.js';
import { calculateWorkHours } from '../services/attendance.service.js';

const ATTENDANCE_COLUMNS = `
  id, user_id, to_char(punch_date, 'YYYY-MM-DD') AS punch_date,
  punch_in_time, punch_out_time, status, work_hours, created_at, updated_at
`;

export async function findByUserAndDate(userId, punchDate) {
  const res = await query(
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
 * 單一入口負責寫入出勤紀錄並一併計算 work_hours（見 design 決策 7），
 * requests-workflow 的補打卡核准將複用此函式。
 *
 * 內部先查詢再依有無既有列決定 INSERT 或 UPDATE：punchIn 在無既有列時呼叫，
 * 若兩個並行請求同時通過各自的查詢，第二個 INSERT 會撞上 UNIQUE(user_id, punch_date)
 * 拋出 23505，由 errorHandler 轉譯為 409（見 design 決策 4，第二道防線）。
 */
export async function upsertAttendance({ userId, punchDate, punchInTime, punchOutTime, status }) {
  const workHours = calculateWorkHours(punchInTime, punchOutTime);
  const existing = await query(
    `SELECT id FROM attendances WHERE user_id = $1 AND punch_date = $2`,
    [userId, punchDate]
  );

  if (existing.rows[0]) {
    const res = await query(
      `UPDATE attendances
       SET punch_in_time = $1, punch_out_time = $2, status = $3, work_hours = $4, updated_at = now()
       WHERE id = $5
       RETURNING ${ATTENDANCE_COLUMNS}`,
      [punchInTime, punchOutTime, status, workHours, existing.rows[0].id]
    );
    return res.rows[0];
  }

  const res = await query(
    `INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
     VALUES ($1, $2, $3, $4, $5, $6)
     RETURNING ${ATTENDANCE_COLUMNS}`,
    [userId, punchDate, punchInTime, punchOutTime, status, workHours]
  );
  return res.rows[0];
}
