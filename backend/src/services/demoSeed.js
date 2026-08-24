import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import bcrypt from 'bcryptjs';
import { calculateWorkHours } from './attendance.service.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const seedFile = path.join(__dirname, '..', '..', '..', 'db', 'seed', '001_seed.sql');

const SALT_ROUNDS = 10;
const DEMO_SETTINGS = { work_start_time: '09:00', work_end_time: '18:00' };

// 種子資料的出勤示範時數改由真正的 calculateWorkHours() 算出（而非手算literal），
// 確保 seed 資料永遠跟工時計算規則同步，規則調整時不會漏改種子資料裡的數字。
// 日期本身不影響結果（工時計算只跟「時間點在一天內的位置」有關），用固定日期即可。
function demoWorkHours(punchInHm, punchOutHm) {
  const punchDate = '2000-01-01';
  return calculateWorkHours(
    `${punchDate}T${punchInHm}:00+08:00`,
    `${punchDate}T${punchOutHm}:00+08:00`,
    punchDate,
    DEMO_SETTINGS,
    'Asia/Taipei',
    { workday: true }
  );
}

// 匯出供 db/scripts/seed.js（CLI 種子腳本）與 backend/tests/helpers/db.js（測試 helper）
// 共用，避免三處各自維護一份幾乎相同的雜湊/佔位字串替換邏輯（見這兩個檔案的匯入）。
export async function buildSeedSql() {
  const [adminHash, managerHash, employeeHash, newHireHash] = await Promise.all([
    bcrypt.hash('Admin123!', SALT_ROUNDS),
    bcrypt.hash('Manager123!', SALT_ROUNDS),
    bcrypt.hash('Employee123!', SALT_ROUNDS),
    bcrypt.hash('Newhire123!', SALT_ROUNDS),
  ]);

  const sql = readFileSync(seedFile, 'utf-8');
  return sql
    .replaceAll('__ADMIN_HASH__', adminHash)
    .replaceAll('__MANAGER_HASH__', managerHash)
    .replaceAll('__EMPLOYEE_HASH__', employeeHash)
    .replaceAll('__NEWHIRE_HASH__', newHireHash)
    .replaceAll('__NORMAL_WORK_HOURS__', String(demoWorkHours('09:05', '18:10')))
    .replaceAll('__LATE_WORK_HOURS__', String(demoWorkHours('09:25', '18:10')));
}

// 獨立成模組是為了讓 demo.service.js 透過 namespace import 呼叫，
// 測試才能以 vi.spyOn 模擬「seed 步驟失敗」（見 demo.service.js 註解、design 決策 2）。
export async function runSeed(client) {
  const seedSql = await buildSeedSql();
  await client.query(seedSql);
}
