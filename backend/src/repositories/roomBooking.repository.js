import { query } from '../config/db.js';

const BOOKING_COLUMNS = `id, room_id, user_id, title, start_time, end_time, status, created_at, updated_at`;

function run(client, text, params) {
  return client ? client.query(text, params) : query(text, params);
}

/**
 * 重疊預檢（SPEC.md §4.4）：僅比對 confirmed 的既有預約，JOIN users 取得預約人姓名
 * 供 409 回應使用。判定式 start_time < $end AND end_time > $start 對應半開區間 '[)' 相交，
 * 必須與資料庫排除約束（見 db/migrations/001_init.sql 的 no_double_booking）完全一致，
 * 否則會出現「應用層允許但資料庫擋下」或反之的不一致（見 design 決策 2）。
 */
export async function findConflicts(roomId, startTime, endTime, { client } = {}) {
  const res = await run(
    client,
    `SELECT rb.id, rb.start_time, rb.end_time, u.name AS booked_by_name
     FROM room_bookings rb
     JOIN users u ON u.id = rb.user_id
     WHERE rb.room_id = $1
       AND rb.status = 'confirmed'
       AND rb.start_time < $3
       AND rb.end_time > $2
     ORDER BY rb.start_time`,
    [roomId, startTime, endTime]
  );
  return res.rows;
}

/**
 * 依日期查詢（供時間軸渲染）：以台北時區判定「屬於哪一天」——單筆預約不得跨日
 * （見 3.1 驗證規則），故比對當日起訖即可涵蓋整筆預約。預設僅回 confirmed（見 design 決策 6）。
 */
export async function findByDate({ date, roomId, status = 'confirmed' } = {}) {
  const conditions = [`(rb.start_time AT TIME ZONE 'Asia/Taipei')::date = $1::date`];
  const params = [date];

  if (roomId) {
    params.push(roomId);
    conditions.push(`rb.room_id = $${params.length}`);
  }
  if (status) {
    params.push(status);
    conditions.push(`rb.status = $${params.length}`);
  }

  const res = await query(
    `SELECT rb.id, rb.room_id, rb.user_id, rb.title, rb.start_time, rb.end_time, rb.status,
            r.name AS room_name, u.name AS booked_by_name
     FROM room_bookings rb
     JOIN rooms r ON r.id = rb.room_id
     JOIN users u ON u.id = rb.user_id
     WHERE ${conditions.join(' AND ')}
     ORDER BY rb.room_id, rb.start_time`,
    params
  );
  return res.rows;
}

export async function create({ roomId, userId, title, startTime, endTime }, { client } = {}) {
  const res = await run(
    client,
    `INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time)
     VALUES ($1, $2, $3, $4, $5)
     RETURNING ${BOOKING_COLUMNS}`,
    [roomId, userId, title, startTime, endTime]
  );
  return res.rows[0];
}

export async function findById(id, { client } = {}) {
  const res = await run(client, `SELECT ${BOOKING_COLUMNS} FROM room_bookings WHERE id = $1`, [id]);
  return res.rows[0] ?? null;
}

export async function cancelById(id, { client } = {}) {
  const res = await run(
    client,
    `UPDATE room_bookings SET status = 'cancelled', updated_at = now()
     WHERE id = $1
     RETURNING ${BOOKING_COLUMNS}`,
    [id]
  );
  return res.rows[0] ?? null;
}

export async function deleteById(id, { client } = {}) {
  const res = await run(client, `DELETE FROM room_bookings WHERE id = $1 RETURNING id`, [id]);
  return res.rows[0] ?? null;
}
