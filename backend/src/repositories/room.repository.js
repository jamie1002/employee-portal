import { query } from '../config/db.js';

const ROOM_COLUMNS = `id, name, capacity, location_info, created_at`;

/**
 * 依 id 排序，確保前端時間軸的場地欄位順序在多次呼叫間保持穩定（見 room-directory spec）。
 */
export async function findAll() {
  const res = await query(`SELECT ${ROOM_COLUMNS} FROM rooms ORDER BY id`);
  return res.rows;
}

export async function findById(id) {
  const res = await query(`SELECT ${ROOM_COLUMNS} FROM rooms WHERE id = $1`, [id]);
  return res.rows[0] ?? null;
}
