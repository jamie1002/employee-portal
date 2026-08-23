import { AppError } from '../utils/AppError.js';
import { logger } from '../utils/logger.js';

// PostgreSQL 錯誤碼轉譯對照（見 openspec/config.yaml 分層慣例）：
// 23505 unique violation      -> 409
// 23P01 exclusion violation   -> 409
// 23503 foreign key violation -> 400
const PG_ERROR_STATUS = {
  '23505': 409,
  '23P01': 409,
  '23503': 400,
};

const PG_ERROR_MESSAGE = {
  '23505': '資料已存在，違反唯一性限制。',
  '23P01': '此操作與既有資料衝突。',
  '23503': '關聯的資料不存在或不合法。',
};

// eslint-disable-next-line no-unused-vars
export function errorHandler(err, req, res, next) {
  if (err instanceof AppError) {
    return res.status(err.statusCode).json({
      error: { message: err.message, code: err.code },
    });
  }

  if (err && typeof err.code === 'string' && PG_ERROR_STATUS[err.code]) {
    const statusCode = PG_ERROR_STATUS[err.code];
    logger.warn({ err }, `PostgreSQL 錯誤碼 ${err.code} 已轉譯為 ${statusCode}`);
    return res.status(statusCode).json({
      error: { message: PG_ERROR_MESSAGE[err.code], code: err.code },
    });
  }

  logger.error({ err }, '未預期的伺服器錯誤');
  return res.status(500).json({
    error: { message: '伺服器發生未預期的錯誤，請稍後再試。' },
  });
}
