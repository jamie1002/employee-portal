import { env } from '../config/env.js';
import { resetDemoData } from '../services/demo.service.js';
import { logger } from '../utils/logger.js';

// 公開展示環境只有一份共用資料庫：任一訪客若真的能把展示帳號密碼改掉，會直接影響
// 之後所有訪客能否用 README 上公告的預設密碼登入。三組展示帳號密碼已在 auth.service.js
// 鎖死不可變更，但訪客仍可能弄亂其他業務資料（申請單、預約等），因此正式環境仍需要
// 定期自動重置。採「閒置才重置」而非固定時間間隔，避免剛好在某位訪客操作到一半時
// 把畫面資料清空——每次有 API 請求進來就更新 lastActivityAt，只有連續閒置超過門檻
// （代表這段時間沒有真人在用）才觸發重置，絕不會打斷正在使用中的人。
let lastActivityAt = Date.now();

export function markActivity() {
  lastActivityAt = Date.now();
}

const CHECK_INTERVAL_MS = 5 * 60 * 1000;

export function scheduleDemoAutoReset() {
  if (env.NODE_ENV !== 'production' || env.DEMO_RESET_IDLE_MINUTES === 0) {
    return null;
  }

  const idleThresholdMs = env.DEMO_RESET_IDLE_MINUTES * 60 * 1000;

  async function runReset() {
    try {
      await resetDemoData();
      logger.info(`展示資料自動重置完成（閒置門檻 ${env.DEMO_RESET_IDLE_MINUTES} 分鐘）`);
    } catch (err) {
      logger.error({ err }, '展示資料自動重置失敗');
    } finally {
      // 重置後刷新閒置基準點，避免下一輪檢查馬上又因「距上次重置已超過門檻」而重複觸發。
      lastActivityAt = Date.now();
    }
  }

  // 每次程序啟動（含 Render 免費方案閒置休眠後被下一位訪客喚醒的冷啟動）都先重置一次，
  // 確保每個新的伺服器生命週期一開始就是乾淨狀態。
  runReset();

  const checkIntervalMs = Math.min(idleThresholdMs, CHECK_INTERVAL_MS);
  return setInterval(() => {
    const idleMs = Date.now() - lastActivityAt;
    if (idleMs >= idleThresholdMs) {
      runReset();
    }
  }, checkIntervalMs);
}
