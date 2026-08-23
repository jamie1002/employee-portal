import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import pg from 'pg';
import 'dotenv/config';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const migrationsDir = path.join(__dirname, '..', 'migrations');

function resolveSsl(connectionString) {
  if (!connectionString) return false;
  const isLocal = /localhost|127\.0\.0\.1|@postgres[:/]/.test(connectionString);
  return isLocal ? false : { rejectUnauthorized: false };
}

async function runMigrations(connectionString) {
  if (!connectionString) {
    console.error('錯誤：未設定 DATABASE_URL，無法執行遷移。');
    process.exit(1);
  }

  const client = new pg.Client({
    connectionString,
    ssl: resolveSsl(connectionString),
  });

  await client.connect();

  const files = readdirSync(migrationsDir)
    .filter((f) => f.endsWith('.sql'))
    .sort();

  console.log(`開始執行遷移，共 ${files.length} 個檔案...`);

  for (const file of files) {
    const sql = readFileSync(path.join(migrationsDir, file), 'utf-8');
    console.log(`  執行中：${file}`);
    await client.query(sql);
    console.log(`  完成：${file}`);
  }

  await client.end();
  console.log('全部遷移執行完成。');
}

const target = process.argv.includes('--test')
  ? process.env.TEST_DATABASE_URL
  : process.env.DATABASE_URL;

runMigrations(target).catch((err) => {
  console.error('遷移執行失敗：', err.message);
  process.exit(1);
});
