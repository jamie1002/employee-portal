import { AppError } from '../utils/AppError.js';
import { verifyToken } from '../utils/jwt.js';
import { findById } from '../repositories/user.repository.js';

const UNAUTHORIZED_MESSAGE = '請先登入';

export async function authenticate(req, res, next) {
  try {
    const header = req.headers.authorization;
    if (!header || !header.startsWith('Bearer ')) {
      throw new AppError(401, UNAUTHORIZED_MESSAGE, 'UNAUTHORIZED');
    }

    const token = header.slice('Bearer '.length);

    let payload;
    try {
      payload = verifyToken(token);
    } catch {
      throw new AppError(401, '登入已逾期或憑證無效，請重新登入', 'INVALID_TOKEN');
    }

    const user = await findById(payload.id);
    if (!user) {
      throw new AppError(401, UNAUTHORIZED_MESSAGE, 'UNAUTHORIZED');
    }

    req.user = { id: user.id, role: user.role, department_id: user.department_id };
    next();
  } catch (err) {
    next(err);
  }
}
