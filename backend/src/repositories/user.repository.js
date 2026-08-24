import { query } from '../config/db.js';

// 明確列出欄位、永不選取 password_hash，供回傳給 API 呼叫端的查詢共用。
const PUBLIC_USER_COLUMNS = `
  u.id, u.name, u.email, u.role, u.department_id, d.name AS department_name,
  u.is_first_login, u.extension_number, to_char(u.hire_date, 'YYYY-MM-DD') AS hire_date,
  u.created_at, u.updated_at
`;

/**
 * 依電子郵件查詢使用者，比對不分大小寫。回傳結果含 password_hash，
 * 僅供登入驗證等後端內部流程使用，不得直接回傳給 API 呼叫端。
 */
export async function findByEmail(email) {
  const res = await query(
    `SELECT id, name, email, password_hash, role, department_id, is_first_login, created_at, updated_at
     FROM users WHERE LOWER(email) = LOWER($1)`,
    [email]
  );
  return res.rows[0] ?? null;
}

/**
 * 依 id 查詢使用者，回傳結果含 password_hash，僅供後端內部流程使用
 *（例如修改密碼前重新比對舊密碼）。
 */
export async function findById(id) {
  const res = await query(
    `SELECT id, name, email, password_hash, role, department_id, is_first_login, created_at, updated_at
     FROM users WHERE id = $1`,
    [id]
  );
  return res.rows[0] ?? null;
}

/**
 * 單一 UPDATE 語句同時設定新密碼雜湊與解除首次登入狀態（見 design 決策 3），
 * 避免拆成兩句造成「密碼已改但 is_first_login 仍為 true」的卡死中間狀態。
 */
export async function updatePassword(id, passwordHash) {
  const res = await query(
    `UPDATE users SET password_hash = $1, is_first_login = false, updated_at = now()
     WHERE id = $2 RETURNING id, is_first_login`,
    [passwordHash, id]
  );
  return res.rows[0] ?? null;
}

/**
 * 供 admin 全公司查詢與 manager 部門成員查詢共用；範圍限縮由服務層決定（見 design 決策 3），
 * 這裡只負責依傳入的 departmentId 過濾，不判斷呼叫者角色。
 */
export async function findAll({ departmentId } = {}) {
  const conditions = [];
  const params = [];
  if (departmentId !== undefined && departmentId !== null) {
    params.push(departmentId);
    conditions.push(`u.department_id = $${params.length}`);
  }
  const whereClause = conditions.length > 0 ? `WHERE ${conditions.join(' AND ')}` : '';

  const res = await query(
    `SELECT ${PUBLIC_USER_COLUMNS}
     FROM users u
     LEFT JOIN departments d ON d.id = u.department_id
     ${whereClause}
     ORDER BY u.id`,
    params
  );
  return res.rows;
}

export async function countByRole(role) {
  const res = await query('SELECT COUNT(*) FROM users WHERE role = $1', [role]);
  return Number(res.rows[0].count);
}

export async function findPublicById(id) {
  const res = await query(
    `SELECT ${PUBLIC_USER_COLUMNS} FROM users u LEFT JOIN departments d ON d.id = u.department_id WHERE u.id = $1`,
    [id]
  );
  return res.rows[0] ?? null;
}

export async function create({ name, email, passwordHash, role, departmentId }) {
  const res = await query(
    `INSERT INTO users (name, email, password_hash, role, department_id, is_first_login)
     VALUES ($1, $2, $3, $4, $5, true)
     RETURNING id`,
    [name, email, passwordHash, role, departmentId ?? null]
  );
  return findPublicById(res.rows[0].id);
}

/**
 * extensionNumber／hireDate 為員工資訊頁「編輯」表單新增的欄位（建立表單不提供，見
 * design 決策：到職日預設新增當天、分機事後才補），undefined 時保留原值，明確傳入
 * null 才清空——用 COALESCE 難以區分「沒傳」與「傳了 null」，故在應用層先決定好
 * 最終值再整句 UPDATE，維持與其他欄位一致的「整份覆蓋」語意但保留舊值 fallback。
 */
export async function update(id, { name, email, role, departmentId, extensionNumber, hireDate }) {
  const res = await query(
    `UPDATE users SET
       name = $1, email = $2, role = $3, department_id = $4,
       extension_number = COALESCE($5, extension_number),
       hire_date = COALESCE($6, hire_date),
       updated_at = now()
     WHERE id = $7
     RETURNING id`,
    [name, email, role, departmentId ?? null, extensionNumber ?? null, hireDate ?? null, id]
  );
  if (!res.rows[0]) return null;
  return findPublicById(id);
}

export async function deleteById(id) {
  const res = await query('DELETE FROM users WHERE id = $1', [id]);
  return res.rowCount > 0;
}
