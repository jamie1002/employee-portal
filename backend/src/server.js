import { app } from './app.js';
import { env } from './config/env.js';
import { logger } from './utils/logger.js';
import { scheduleDemoAutoReset } from './jobs/demoAutoReset.js';
import { scheduleAbsentAutoMark } from './jobs/absentAutoMark.js';

app.listen(env.PORT, () => {
  logger.info(`後端伺服器已啟動，監聽連接埠 ${env.PORT}（環境：${env.NODE_ENV}）`);
  scheduleDemoAutoReset();
  // 曠職自動標記不分環境都要跑（本機開發也需要看到效果），不像展示資料重置只限正式環境。
  scheduleAbsentAutoMark();
});
