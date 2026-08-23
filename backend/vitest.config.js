import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    environment: 'node',
    setupFiles: ['./tests/setup.js'],
    // 所有測試共用同一個測試資料庫，並行執行會互相清空彼此的資料，
    // 因此關閉檔案層級的平行化，改為依序執行（見 design.md 決策 4）。
    fileParallelism: false,
    testTimeout: 15000,
  },
});
