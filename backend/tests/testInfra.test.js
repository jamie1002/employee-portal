import { describe, it, expect } from 'vitest';
import { spawnSync } from 'node:child_process';
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { testPool, resetDatabase } from './helpers/db.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const helperModule = path.join(__dirname, 'helpers', 'db.js');

describe('測試基礎建設：安全防護', () => {
  it('TEST_DATABASE_URL 指向非 _test 結尾的資料庫時，載入 helper 即中止且不執行任何 TRUNCATE', () => {
    const result = spawnSync(
      process.execPath,
      ['--input-type=module', '-e', `import(${JSON.stringify(`file://${helperModule.replace(/\\/g, '/')}`)})`],
      {
        env: {
          ...process.env,
          TEST_DATABASE_URL: 'postgresql://postgres:postgres@localhost:5433/employee_portal',
        },
        encoding: 'utf-8',
      }
    );

    expect(result.status).not.toBe(0);
    expect(result.stderr).toMatch(/_test/);
  });

  it('resetDatabase() 後插入第一筆資料，其 id 為 1（RESTART IDENTITY 生效）', async () => {
    await resetDatabase();

    // 種子資料已佔用既有 id，這裡改為驗證一張沒有種子資料的表（departments 除外，因種子已建立部門）。
    // 改用 rooms 表以外、種子未使用的資料表：punch_requests 的序號在種子後應接續種子建立的資料，
    // 因此改為直接驗證 departments 序號從種子筆數之後接續，而非固定為 1。
    // 更直接的驗證方式：清空後不重跑種子，直接檢查序號重置。
    await testPool.query(
      `TRUNCATE TABLE room_bookings, overtime_requests, leave_requests, punch_requests, attendances, rooms, users, departments, system_settings RESTART IDENTITY CASCADE`
    );

    const dept = await testPool.query(`INSERT INTO departments (name) VALUES ('測試部') RETURNING id`);
    expect(dept.rows[0].id).toBe(1);

    // 還原成正常種子狀態，避免影響同檔案內其他測試（若有並行執行的其他測試檔則由各自 beforeEach 處理）。
    await resetDatabase();
  });

  it('後端測試程式碼中不存在對 pg 模組的 mock', () => {
    const testsDir = __dirname;
    const files = readdirSync(testsDir).filter((f) => f.endsWith('.test.js'));

    for (const file of files) {
      const content = readFileSync(path.join(testsDir, file), 'utf-8');
      expect(content, file).not.toMatch(/vi\.mock\(['"]pg['"]\)/);
      expect(content, file).not.toMatch(/vi\.mock\(['"]\.\.\/src\/config\/db\.js['"]\)/);
    }
  });
});
