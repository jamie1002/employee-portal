import { defineConfig } from '@playwright/test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.join(__dirname, '..');

export default defineConfig({
  testDir: __dirname,
  fullyParallel: false,
  // 單一 worker 依檔名字母序循序執行：多個 spec 檔共用同一份展示資料庫（無隔離的
  // 交易邊界），例如場地借用測試固定使用未來日期避免撞期，但仍以單一 worker 循序
  // 執行降低跨檔互相干擾的風險，且各檔輸出（trace／截圖）也較容易對應閱讀。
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
      command: 'python -m app.server',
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
