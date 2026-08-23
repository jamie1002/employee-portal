import pg from 'pg';
import { env } from './env.js';

function resolveSsl(connectionString) {
  const isLocal = /localhost|127\.0\.0\.1|@postgres[:/]/.test(connectionString);
  return isLocal ? false : { rejectUnauthorized: false };
}

export const pool = new pg.Pool({
  connectionString: env.DATABASE_URL,
  ssl: resolveSsl(env.DATABASE_URL),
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
