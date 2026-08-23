import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import pg from 'pg';
import bcrypt from 'bcryptjs';
import 'dotenv/config';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const seedFile = path.join(__dirname, '..', 'seed', '001_seed.sql');

const SALT_ROUNDS = 10;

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

  const [adminHash, managerHash, employeeHash] = await Promise.all([
    bcrypt.hash('Admin123!', SALT_ROUNDS),
    bcrypt.hash('Manager123!', SALT_ROUNDS),
    bcrypt.hash('Employee123!', SALT_ROUNDS),
  ]);

  let sql = readFileSync(seedFile, 'utf-8');
  sql = sql
    .replaceAll('__ADMIN_HASH__', adminHash)
    .replaceAll('__MANAGER_HASH__', managerHash)
    .replaceAll('__EMPLOYEE_HASH__', employeeHash);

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
