import { AppError } from '../utils/AppError.js';
import { findById } from '../repositories/user.repository.js';

/**
 * 限制端點僅特定角色可存取。必須排在 authenticate 之後，
 * 否則未帶 token 的請求會得到 403 而非 401（見 design 決策 6）。
 */
export function authorize(...roles) {
  return (req, res, next) => {
    if (!roles.includes(req.user?.role)) {
      return next(new AppError(403, '權限不足，無法執行此操作', 'FORBIDDEN'));
    }
    next();
  };
}

/**
 * 部門範圍限制：admin 不受限；manager 僅能操作同部門成員，
 * 目標成員部門為 NULL 時一律拒絕（無法確認同部門）。
 * getTargetUserId(req) 回傳目標使用者 id，可為 async。
 */
export function assertSameDepartment(getTargetUserId) {
  return async (req, res, next) => {
    try {
      if (req.user.role === 'admin') {
        return next();
      }

      const targetUserId = await getTargetUserId(req);
      const targetUser = await findById(targetUserId);

      if (
        !targetUser ||
        targetUser.department_id === null ||
        targetUser.department_id !== req.user.department_id
      ) {
        return next(new AppError(403, '僅能操作所屬部門成員的資料', 'FORBIDDEN'));
      }

      next();
    } catch (err) {
      next(err);
    }
  };
}

/**
 * 禁止自審：申請人等於當前使用者時一律拒絕，admin 亦適用。
 * getOwnerId(req) 回傳申請單的申請人 id，可為 async。
 */
export function assertNotSelfReview(getOwnerId) {
  return async (req, res, next) => {
    try {
      const ownerId = await getOwnerId(req);
      if (ownerId === req.user.id) {
        return next(new AppError(403, '不得審核自己送出的申請', 'FORBIDDEN'));
      }
      next();
    } catch (err) {
      next(err);
    }
  };
}
