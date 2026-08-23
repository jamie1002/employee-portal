import { z } from 'zod';
import dotenv from 'dotenv';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

// 明確指向專案根目錄的 .env，不依賴目前工作目錄（npm workspace 執行時
// CWD 會是 backend/，若用 'dotenv/config' 預設行為將找不到根目錄的 .env）。
const __dirname = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.join(__dirname, '..', '..', '..', '.env') });

const envSchema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  PORT: z.coerce.number().default(3000),
  APP_TIMEZONE: z.string().default('Asia/Taipei'),
  DATABASE_URL: z.string().min(1, 'DATABASE_URL 為必填環境變數'),
  TEST_DATABASE_URL: z.string().optional(),
  JWT_SECRET: z.string().min(1, 'JWT_SECRET 為必填環境變數'),
  JWT_EXPIRES_IN: z.string().default('8h'),
  CORS_ORIGINS: z.string().optional(),
  SMTP_HOST: z.string().optional(),
  SMTP_PORT: z.coerce.number().optional(),
  SMTP_USER: z.string().optional(),
  SMTP_PASS: z.string().optional(),
  SMTP_FROM: z.string().optional(),
  // 公開展示環境的共用資料庫會被所有訪客的操作互相影響，因此正式環境需要定期自動
  // 重置，不能只靠 admin 手動點擊。採「連續閒置達此門檻（分鐘）才重置」而非固定時間
  // 間隔，避免打斷正在使用中的訪客（見 jobs/demoAutoReset.js）。設為 0 可關閉。
  DEMO_RESET_IDLE_MINUTES: z.coerce.number().int().nonnegative().default(15),
});

function loadEnv() {
  const result = envSchema.safeParse(process.env);

  if (!result.success) {
    console.error('環境變數驗證失敗，應用程式無法啟動：');
    for (const issue of result.error.issues) {
      console.error(`  - ${issue.path.join('.')}：${issue.message}`);
    }
    process.exit(1);
  }

  const env = result.data;

  if (env.NODE_ENV === 'production') {
    if (!env.CORS_ORIGINS || env.CORS_ORIGINS.trim() === '*') {
      console.error(
        '錯誤：正式環境（NODE_ENV=production）下 CORS_ORIGINS 未設定或設為萬用字元 "*"，' +
          '為避免不安全的設定上線，應用程式拒絕啟動。請於環境變數中明確列出允許的來源網域。'
      );
      process.exit(1);
    }
  }

  return env;
}

export const env = loadEnv();
