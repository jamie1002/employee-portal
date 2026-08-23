import { loginSchema, changePasswordSchema } from '../validators/auth.schema.js';
import { AppError } from '../utils/AppError.js';
import * as authService from '../services/auth.service.js';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

export async function login(req, res, next) {
  try {
    const parsed = loginSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const { token, user } = await authService.login(parsed.data);
    res.status(200).json({ token, user });
  } catch (err) {
    next(err);
  }
}

export async function getMe(req, res, next) {
  try {
    const user = await authService.getCurrentUser(req.user.id);
    res.status(200).json({ user });
  } catch (err) {
    next(err);
  }
}

export async function changePassword(req, res, next) {
  try {
    const parsed = changePasswordSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const user = await authService.changePassword(req.user.id, parsed.data);
    res.status(200).json({ user });
  } catch (err) {
    next(err);
  }
}
