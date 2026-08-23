import pg from 'pg';
import { env } from './env.js';

// 測試環境下，app 自身的 pool 也必須連到 TEST_DATABASE_URL，
// 否則 supertest 打 app 時查到的是開發資料庫，
// 而 tests/helpers/db.js 的 resetDatabase() 清空與重建種子的卻是另一個資料庫（見 openspec/specs/test-infrastructure）。
function resolveConnectionString() {
  if (env.NODE_ENV === 'test') {
    if (!env.TEST_DATABASE_URL) {
      throw new Error('錯誤：NODE_ENV=test 時必須設定 TEST_DATABASE_URL。');
    }
    return env.TEST_DATABASE_URL;
  }
  return env.DATABASE_URL;
}

function resolveSsl(connectionString) {
  const isLocal = /localhost|127\.0\.0\.1|@postgres[:/]/.test(connectionString);
  return isLocal ? false : { rejectUnauthorized: false };
}

const connectionString = resolveConnectionString();

export const pool = new pg.Pool({
  connectionString,
  ssl: resolveSsl(connectionString),
});

/**
 * 執行單一參數化查詢。
 */
export async function query(text, params) {
  return pool.query(text, params);
}

/**
 * 在單一交易內執行一連串操作，任一步驟失敗則整體回滾。
 * 交易內的所有查詢必須使用傳入的 client，不可混用 pool.query()，
 * 否則那些查詢會在交易之外執行，回滾時不會被撤銷。
 */
export async function withTransaction(fn) {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const result = await fn(client);
    await client.query('COMMIT');
    return result;
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}
