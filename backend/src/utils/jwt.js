import jwt from 'jsonwebtoken';
import { env } from '../config/env.js';

/**
 * 簽發 JWT。payload 僅應包含 { id, role, department_id }（見 design 決策 2）。
 */
export function signToken(payload) {
  return jwt.sign(payload, env.JWT_SECRET, { expiresIn: env.JWT_EXPIRES_IN });
}

/**
 * 驗證並解碼 JWT，簽章不符或已過期皆會拋出 jsonwebtoken 的原生錯誤。
 */
export function verifyToken(token) {
  return jwt.verify(token, env.JWT_SECRET);
}
