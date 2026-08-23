import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import bcrypt from 'bcryptjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const seedFile = path.join(__dirname, '..', '..', '..', 'db', 'seed', '001_seed.sql');

const SALT_ROUNDS = 10;

async function buildSeedSql() {
  const [adminHash, managerHash, employeeHash] = await Promise.all([
    bcrypt.hash('Admin123!', SALT_ROUNDS),
    bcrypt.hash('Manager123!', SALT_ROUNDS),
    bcrypt.hash('Employee123!', SALT_ROUNDS),
  ]);

  const sql = readFileSync(seedFile, 'utf-8');
  return sql
    .replaceAll('__ADMIN_HASH__', adminHash)
    .replaceAll('__MANAGER_HASH__', managerHash)
    .replaceAll('__EMPLOYEE_HASH__', employeeHash);
}

// 獨立成模組是為了讓 demo.service.js 透過 namespace import 呼叫，
// 測試才能以 vi.spyOn 模擬「seed 步驟失敗」（見 demo.service.js 註解、design 決策 2）。
export async function runSeed(client) {
  const seedSql = await buildSeedSql();
  await client.query(seedSql);
}
