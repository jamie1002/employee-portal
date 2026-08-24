import pg from 'pg';
import 'dotenv/config';
import { buildSeedSql } from '../../backend/src/services/demoSeed.js';

function resolveSsl(connectionString) {
  if (!connectionString) return false;
  const isLocal = /localhost|127\.0\.0\.1|@postgres[:/]/.test(connectionString);
  return isLocal ? false : { rejectUnauthorized: false };
}

async function runSeed(connectionString) {
  if (!connectionString) {
    console.error('錯誤：未設定 DATABASE_URL，無法執行種子腳本。');
    process.exit(1);
  }

  const sql = await buildSeedSql();

  const client = new pg.Client({
    connectionString,
    ssl: resolveSsl(connectionString),
  });

  await client.connect();
  console.log('開始執行種子資料...');
  await client.query(sql);
  console.log('種子資料寫入完成：三組展示帳號、部門、系統設定、場地與示範資料。');
  await client.end();
}

const target = process.argv.includes('--test')
  ? process.env.TEST_DATABASE_URL
  : process.env.DATABASE_URL;

runSeed(target).catch((err) => {
  console.error('種子腳本執行失敗：', err.message);
  process.exit(1);
});
