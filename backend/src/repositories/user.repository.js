import { query } from '../config/db.js';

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
