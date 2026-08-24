import { query } from '../config/db.js';

const VALID_TABLES = new Set(['punch_requests', 'leave_requests', 'overtime_requests']);

// 僅 punch_requests 有 DATE 欄位；其餘資料表的區間欄位皆為 TIMESTAMPTZ，不需此轉換。
const DATE_COLUMNS = { punch_requests: 'target_date' };

function assertValidTable(table) {
  if (!VALID_TABLES.has(table)) {
    throw new Error(`不合法的申請單資料表名稱：${table}`);
  }
}

function run(client, text, params) {
  return client ? client.query(text, params) : query(text, params);
}

// SELECT ... FROM 情境下帶別名；額外以 to_char 覆蓋日期欄位避免 pg 預設把 DATE 解析成
// Date 物件造成時區位移（見 attendance.repository.js 的既有慣例）。同名欄位重複出現時，
// node-pg 會以較晚出現的（此處即 to_char 版本）覆蓋前者。
function selectColumns(alias, table) {
  const dateColumn = DATE_COLUMNS[table];
  if (!dateColumn) return `${alias}.*`;
  return `${alias}.*, to_char(${alias}.${dateColumn}, 'YYYY-MM-DD') AS ${dateColumn}`;
}

// INSERT/UPDATE ... RETURNING 情境下沒有別名。
function returningColumns(table) {
  const dateColumn = DATE_COLUMNS[table];
  if (!dateColumn) return '*';
  return `*, to_char(${dateColumn}, 'YYYY-MM-DD') AS ${dateColumn}`;
}

/**
 * 通用建立：data 為欄位名到值的映射，呼叫端負責提供該資料表需要的欄位。
 * table 一律來自程式內部固定字面值（不接受外部輸入），故以字串拼接組出欄位清單是安全的。
 */
export async function create(table, data) {
  assertValidTable(table);
  const columns = Object.keys(data);
  const values = Object.values(data);
  const placeholders = columns.map((_, i) => `$${i + 1}`).join(', ');

  const res = await query(
    `INSERT INTO ${table} (${columns.join(', ')})
     VALUES (${placeholders})
     RETURNING ${returningColumns(table)}`,
    values
  );
  return res.rows[0];
}

/**
 * 附帶申請人所屬部門 id（供 requestReview.service 的部門範圍檢查使用，不需再多一次查詢）。
 * 供交易內審核流程呼叫時可傳入 client，確保與交易內其他查詢使用同一連線。
 */
export async function findById(table, id, { client } = {}) {
  assertValidTable(table);
  const res = await run(
    client,
    `SELECT ${selectColumns('r', table)}, u.department_id AS applicant_department_id
     FROM ${table} r
     JOIN users u ON u.id = r.user_id
     WHERE r.id = $1`,
    [id]
  );
  return res.rows[0] ?? null;
}

export async function findByUser(table, userId, { status } = {}) {
  assertValidTable(table);
  const conditions = ['r.user_id = $1'];
  const params = [userId];

  if (status) {
    params.push(status);
    conditions.push(`r.status = $${params.length}`);
  }

  const res = await query(
    `SELECT ${selectColumns('r', table)},
            u.name AS applicant_name, d.name AS department_name, reviewer.name AS reviewer_name
     FROM ${table} r
     JOIN users u ON u.id = r.user_id
     LEFT JOIN departments d ON d.id = u.department_id
     LEFT JOIN users reviewer ON reviewer.id = r.reviewer_id
     WHERE ${conditions.join(' AND ')}
     ORDER BY r.created_at DESC`,
    params
  );
  return res.rows;
}

/**
 * 待審清單：manager 限所屬部門，且固定排除自己送出的申請
 *（見 design 決策 6：在資料源頭排除，避免使用者點進去才收到 403）。
 * admin 是唯一管理者、沒有代理人可以審核 admin 自己送出的申請，因此 admin 不排除自己
 * 送出的申請——否則自審豁免（requestReview.service.js）會是死code：admin 永遠看不到
 * 自己的申請出現在待審清單裡，也就永遠點不到「核准」。
 */
export async function findPending(table, reviewer) {
  assertValidTable(table);
  const conditions = [`r.status = 'pending'`];
  const params = [];

  if (reviewer.role !== 'admin') {
    params.push(reviewer.id);
    conditions.push(`r.user_id <> $${params.length}`);
  }

  if (reviewer.role === 'manager') {
    params.push(reviewer.department_id);
    conditions.push(`u.department_id = $${params.length}`);
  }

  const res = await query(
    `SELECT ${selectColumns('r', table)}, u.name AS applicant_name, d.name AS department_name
     FROM ${table} r
     JOIN users u ON u.id = r.user_id
     LEFT JOIN departments d ON d.id = u.department_id
     WHERE ${conditions.join(' AND ')}
     ORDER BY r.created_at ASC`,
    params
  );
  return res.rows;
}

/**
 * 更新審核結果。呼叫端須在 withTransaction() 的 client 內呼叫，
 * 確保與同一交易內其餘查詢（含核准後的副作用）一致提交或回滾。
 */
export async function updateReview(table, id, { status, reviewerId, reviewNote }, { client } = {}) {
  assertValidTable(table);
  const res = await run(
    client,
    `UPDATE ${table}
     SET status = $1, reviewer_id = $2, review_note = $3, reviewed_at = now()
     WHERE id = $4
     RETURNING ${returningColumns(table)}`,
    [status, reviewerId, reviewNote, id]
  );
  return res.rows[0];
}
