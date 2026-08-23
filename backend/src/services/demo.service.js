import { withTransaction } from '../config/db.js';
import { BUSINESS_TABLES } from '../config/businessTables.js';
import * as demoSeed from './demoSeed.js';

async function truncateBusinessTables(client) {
  await client.query(`TRUNCATE TABLE ${BUSINESS_TABLES.join(', ')} RESTART IDENTITY CASCADE`);
}

async function collectCounts(client) {
  const counts = {};
  for (const table of BUSINESS_TABLES) {
    const res = await client.query(`SELECT COUNT(*) FROM ${table}`);
    counts[table] = Number(res.rows[0].count);
  }
  return counts;
}

/**
 * 於單一交易內清空全部業務資料表並重新載入種子資料。TRUNCATE 後 seed 失敗會留下
 * 沒有任何帳號的空資料庫、沒有人能再登入去修，因此交易保護是必要的而非可選的
 * （見 design 決策 2）。
 */
export async function resetDemoData() {
  return withTransaction(async (client) => {
    await truncateBusinessTables(client);
    await demoSeed.runSeed(client);
    return collectCounts(client);
  });
}
