import nodemailer from 'nodemailer';
import { env } from '../config/env.js';
import { logger } from '../utils/logger.js';

const APP_URL = env.CORS_ORIGINS?.split(',')[0]?.trim() || 'http://localhost:5173';

function isSmtpConfigured() {
  return Boolean(env.SMTP_HOST && env.SMTP_USER && env.SMTP_PASS);
}

let cachedTransporter = null;

function getTransporter() {
  if (!cachedTransporter) {
    cachedTransporter = nodemailer.createTransport({
      host: env.SMTP_HOST,
      port: env.SMTP_PORT ?? 587,
      auth: { user: env.SMTP_USER, pass: env.SMTP_PASS },
    });
  }
  return cachedTransporter;
}

function summarize(text, maxLength = 80) {
  if (!text) return '';
  return text.length > maxLength ? `${text.slice(0, maxLength)}…` : text;
}

/**
 * 容錯發信：SMTP 未設定時走模擬分支，SMTP 已設定但發送失敗時僅記錄錯誤。
 * 兩種情況皆回傳成功結果，呼叫端不得以此回傳值決定 API 成敗（見 design 決策 1）。
 */
export async function sendMail({ to, subject, text, html }) {
  if (!isSmtpConfigured()) {
    logger.info(
      { to, subject },
      `【模擬發信】未設定 SMTP，改以日誌輸出信件內容 —— 收件者：${to}，主旨：${subject}，內文摘要：${summarize(text)}`
    );
    return { ok: true, simulated: true };
  }

  try {
    await getTransporter().sendMail({
      from: env.SMTP_FROM || 'Employee Portal <no-reply@example.com>',
      to,
      subject,
      text,
      html,
    });
    return { ok: true, simulated: false };
  } catch (error) {
    logger.error({ err: error, to, subject }, '發送通知信失敗');
    return { ok: false, error };
  }
}

/**
 * 新帳號通知信：僅含登入用電子郵件與系統網址，刻意不含明文密碼（見 SPEC.md §6.4）。
 */
export function buildAccountCreatedMail({ name, email }) {
  const subject = 'Employee Portal 帳號已建立';
  const text =
    `${name} 您好：\n\n` +
    `系統管理者已為您建立 Employee Portal 帳號。\n` +
    `登入電子郵件：${email}\n` +
    `系統網址：${APP_URL}\n\n` +
    `首次登入需修改密碼，請使用管理者提供的初始密碼登入後依畫面指示完成設定。`;
  const html = `
    <p>${name} 您好：</p>
    <p>系統管理者已為您建立 Employee Portal 帳號。</p>
    <p>登入電子郵件：${email}</p>
    <p>系統網址：<a href="${APP_URL}">${APP_URL}</a></p>
    <p>首次登入需修改密碼，請使用管理者提供的初始密碼登入後依畫面指示完成設定。</p>
  `;
  return { to: email, subject, text, html };
}
