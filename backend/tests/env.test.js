import { describe, it, expect } from 'vitest';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const envModule = path.join(__dirname, '..', 'src', 'config', 'env.js');

describe('env：環境變數驗證', () => {
  it('缺少 JWT_SECRET 時以可讀錯誤終止程序', () => {
    const result = spawnSync(
      process.execPath,
      ['--input-type=module', '-e', `import(${JSON.stringify(`file://${envModule.replace(/\\/g, '/')}`)})`],
      {
        env: {
          ...process.env,
          DATABASE_URL: 'postgresql://postgres:postgres@localhost:5432/employee_portal',
          JWT_SECRET: '',
        },
        encoding: 'utf-8',
      }
    );

    expect(result.status).not.toBe(0);
    expect(result.stderr).toMatch(/JWT_SECRET/);
  });

  it('缺少 DATABASE_URL 時以可讀錯誤終止程序', () => {
    const result = spawnSync(
      process.execPath,
      ['--input-type=module', '-e', `import(${JSON.stringify(`file://${envModule.replace(/\\/g, '/')}`)})`],
      {
        env: {
          ...process.env,
          DATABASE_URL: '',
          JWT_SECRET: 'some-secret',
        },
        encoding: 'utf-8',
      }
    );

    expect(result.status).not.toBe(0);
    expect(result.stderr).toMatch(/DATABASE_URL/);
  });
});
