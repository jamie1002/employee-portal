import { AppError } from '../utils/AppError.js';
import { signToken } from '../utils/jwt.js';
import { hashPassword, comparePassword } from '../utils/password.js';
import { findByEmail, findById, updatePassword } from '../repositories/user.repository.js';

// 帳號不存在與密碼錯誤回傳完全相同的訊息與狀態碼，避免使用者列舉（見 design 決策 4）。
const INVALID_CREDENTIALS_MESSAGE = '電子郵件或密碼錯誤';

// 三組展示帳號的帳密須永遠與 README 公告的值一致，任何訪客都能直接登入。
// 僅在前端擋掉還不夠（有人可能直接呼叫 API），故在服務層一併鎖死，不論呼叫來源。
const DEMO_ACCOUNT_EMAILS = new Set(['admin@demo.com', 'manager@demo.com', 'employee@demo.com']);

function toPublicUser(user) {
  return {
    id: user.id,
    name: user.name,
    email: user.email,
    role: user.role,
    department_id: user.department_id,
    is_first_login: user.is_first_login,
  };
}

export async function login({ email, password }) {
  const user = await findByEmail(email);
  if (!user) {
    throw new AppError(401, INVALID_CREDENTIALS_MESSAGE, 'INVALID_CREDENTIALS');
  }

  const isMatch = await comparePassword(password, user.password_hash);
  if (!isMatch) {
    throw new AppError(401, INVALID_CREDENTIALS_MESSAGE, 'INVALID_CREDENTIALS');
  }

  const token = signToken({
    id: user.id,
    role: user.role,
    department_id: user.department_id,
  });

  return { token, user: toPublicUser(user) };
}

export async function getCurrentUser(userId) {
  const user = await findById(userId);
  if (!user) {
    throw new AppError(401, '使用者不存在', 'USER_NOT_FOUND');
  }
  return toPublicUser(user);
}

export async function changePassword(userId, { oldPassword, newPassword }) {
  const user = await findById(userId);
  if (!user) {
    throw new AppError(401, '使用者不存在', 'USER_NOT_FOUND');
  }

  if (DEMO_ACCOUNT_EMAILS.has(user.email.toLowerCase())) {
    throw new AppError(403, '展示帳號密碼固定不可變更，請建立新員工帳號體驗此功能', 'DEMO_ACCOUNT_PASSWORD_LOCKED');
  }

  const isMatch = await comparePassword(oldPassword, user.password_hash);
  if (!isMatch) {
    throw new AppError(401, '舊密碼不正確', 'INVALID_OLD_PASSWORD');
  }

  const isSameAsOld = await comparePassword(newPassword, user.password_hash);
  if (isSameAsOld) {
    throw new AppError(400, '新密碼不得與目前密碼相同', 'PASSWORD_UNCHANGED');
  }

  const newPasswordHash = await hashPassword(newPassword);
  const updated = await updatePassword(userId, newPasswordHash);
  if (!updated || updated.id !== userId) {
    throw new AppError(500, '密碼更新失敗，請稍後再試', 'PASSWORD_UPDATE_FAILED');
  }

  return getCurrentUser(userId);
}
