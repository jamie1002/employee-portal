import { app } from './app.js';
import { env } from './config/env.js';
import { logger } from './utils/logger.js';
import { scheduleDemoAutoReset } from './jobs/demoAutoReset.js';

app.listen(env.PORT, () => {
  logger.info(`後端伺服器已啟動，監聽連接埠 ${env.PORT}（環境：${env.NODE_ENV}）`);
  scheduleDemoAutoReset();
});
