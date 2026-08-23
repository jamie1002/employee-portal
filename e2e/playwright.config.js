import { defineConfig } from '@playwright/test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.join(__dirname, '..');

export default defineConfig({
  testDir: __dirname,
  fullyParallel: false,
  // 單一 worker 依檔名字母序循序執行：多個 spec 檔共用同一份種子帳號的可變狀態
  // （如 is_first_login 一旦變為 false 便不會再變回 true），auth.spec.js 依賴自己
  // 是第一個觸碰 employee 帳號的測試檔，跨檔並行執行會使執行順序不確定而互相干擾。
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: [
    {
      command: 'node src/server.js',
      cwd: path.join(repoRoot, 'backend'),
      url: 'http://localhost:3000/api/health',
      reuseExistingServer: !process.env.CI,
      timeout: 30000,
    },
    {
      command: 'npx vite --port 5173',
      cwd: path.join(repoRoot, 'frontend'),
      url: 'http://localhost:5173',
      reuseExistingServer: !process.env.CI,
      timeout: 30000,
    },
  ],
});
