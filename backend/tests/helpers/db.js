import pg from 'pg';
import bcrypt from 'bcryptjs';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import 'dotenv/config';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.join(__dirname, '..', '..', '..');
const migrationFile = path.join(repoRoot, 'db', 'migrations', '001_init.sql');
const seedFile = path.join(repoRoot, 'db', 'seed', '001_seed.sql');

// dotenv/config 預設載入 CWD 下的 .env；vitest 從 repo 根目錄執行，
// 但為求穩健仍明確補載入一次根目錄的 .env（若已載入則不覆蓋既有變數）。
import dotenv from 'dotenv';
dotenv.config({ path: path.join(repoRoot, '.env') });

const TEST_DATABASE_URL = process.env.TEST_DATABASE_URL;

function assertIsTestDatabase(connectionString) {
  if (!connectionString) {
    throw new Error(
      '錯誤：未設定 TEST_DATABASE_URL，測試中止。請確認 .env 已設定測試專用資料庫連線字串。'
    );
  }

  let dbName;
  try {
    dbName = new URL(connectionString).pathname.replace(/^\//, '');
  } catch {
    throw new Error('錯誤：TEST_DATABASE_URL 格式不合法，測試中止。');
  }

  if (!dbName.endsWith('_test')) {
    throw new Error(
      `錯誤：TEST_DATABASE_URL 指向的資料庫名稱「${dbName}」不以 _test 結尾，` +
        '為避免誤清空開發資料庫，測試在執行任何清空動作之前已中止。'
    );
  }
}

// 模組載入時立即檢查，確保任何清空動作發生前這道防線已經生效。
assertIsTestDatabase(TEST_DATABASE_URL);

function resolveSsl(connectionString) {
  const isLocal = /localhost|127\.0\.0\.1|@postgres[:/]/.test(connectionString);
  return isLocal ? false : { rejectUnauthorized: false };
}

export const testPool = new pg.Pool({
  connectionString: TEST_DATABASE_URL,
  ssl: resolveSsl(TEST_DATABASE_URL),
});

let migrated = false;

async function ensureConnection() {
  try {
    await testPool.query('SELECT 1');
  } catch (err) {
    throw new Error(
      '錯誤：無法連線至測試資料庫。請先執行 `docker compose up -d` 啟動測試用 PostgreSQL（port 5433），' +
        `再重新執行測試。原始錯誤：${err.message}`
    );
  }
}

async function ensureMigrated() {
  if (migrated) return;
  await ensureConnection();
  const sql = readFileSync(migrationFile, 'utf-8');
  await testPool.query(sql);
  migrated = true;
}

const SALT_ROUNDS = 10;
let cachedHashes = null;

async function getDemoHashes() {
  if (cachedHashes) return cachedHashes;
  const [adminHash, managerHash, employeeHash] = await Promise.all([
    bcrypt.hash('Admin123!', SALT_ROUNDS),
    bcrypt.hash('Manager123!', SALT_ROUNDS),
    bcrypt.hash('Employee123!', SALT_ROUNDS),
  ]);
  cachedHashes = { adminHash, managerHash, employeeHash };
  return cachedHashes;
}

/**
 * 清空測試資料庫中的全部業務資料表並重新載入種子資料。
 * 供各測試檔於 beforeEach 呼叫，確保測試可任意順序執行且互不污染。
 */
export async function resetDatabase() {
  assertIsTestDatabase(TEST_DATABASE_URL);
  await ensureMigrated();

  const { adminHash, managerHash, employeeHash } = await getDemoHashes();
  let sql = readFileSync(seedFile, 'utf-8');
  sql = sql
    .replaceAll('__ADMIN_HASH__', adminHash)
    .replaceAll('__MANAGER_HASH__', managerHash)
    .replaceAll('__EMPLOYEE_HASH__', employeeHash);

  await testPool.query(sql);
}

/**
 * 供測試檔於 beforeEach 呼叫的便捷入口。
 */
export async function setupTestDb() {
  await resetDatabase();
}

export async function closeTestDb() {
  await testPool.end();
}
