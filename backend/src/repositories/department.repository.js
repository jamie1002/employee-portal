import { query } from '../config/db.js';

const DEPARTMENT_LIST_QUERY = `
  SELECT
    d.id,
    d.name,
    d.manager_id,
    m.name AS manager_name,
    COUNT(u.id) AS member_count,
    d.created_at,
    d.updated_at
  FROM departments d
  LEFT JOIN users m ON m.id = d.manager_id
  LEFT JOIN users u ON u.department_id = d.id
  GROUP BY d.id, m.name
  ORDER BY d.id
`;

/**
 * 部門清單含主管姓名（LEFT JOIN，主管懸缺時為 null）與成員人數（見 spec：部門管理）。
 */
export async function findAll() {
  const res = await query(DEPARTMENT_LIST_QUERY);
  return res.rows.map((row) => ({ ...row, member_count: Number(row.member_count) }));
}

export async function findById(id) {
  const res = await query('SELECT id, name, manager_id, created_at, updated_at FROM departments WHERE id = $1', [
    id,
  ]);
  return res.rows[0] ?? null;
}

export async function create({ name, managerId }) {
  const res = await query(
    `INSERT INTO departments (name, manager_id) VALUES ($1, $2)
     RETURNING id, name, manager_id, created_at, updated_at`,
    [name, managerId ?? null]
  );
  return res.rows[0];
}

export async function update(id, { name, managerId }) {
  const res = await query(
    `UPDATE departments SET name = $1, manager_id = $2, updated_at = now()
     WHERE id = $3
     RETURNING id, name, manager_id, created_at, updated_at`,
    [name, managerId ?? null, id]
  );
  return res.rows[0] ?? null;
}

// 成員的 department_id 由外鍵 ON DELETE SET NULL 自動處理，成員本身不受影響（見 spec）。
export async function deleteById(id) {
  const res = await query('DELETE FROM departments WHERE id = $1', [id]);
  return res.rowCount > 0;
}
