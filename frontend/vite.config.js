import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    fs: {
      // 允許開發伺服器讀取專案根目錄的 docs/USER_GUIDE.md（見 LoginPage 的「查看專案說明」
      // 功能，以 `?raw` 匯入渲染成頁內模態框，v1.6 起改讀使用手冊而非 README.md）；
      // build 階段的 `?raw` 匯入不受此限制影響。
      allow: ['..'],
    },
    proxy: {
      '/api': {
        target: 'http://localhost:3000',
        changeOrigin: true,
      },
    },
  },
});
