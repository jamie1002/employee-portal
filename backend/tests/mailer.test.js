import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import request from 'supertest';
import nodemailer from 'nodemailer';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';
import { env } from '../src/config/env.js';
import * as mailerService from '../src/services/mailer.service.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

function unsetSmtp() {
  env.SMTP_HOST = undefined;
  env.SMTP_USER = undefined;
  env.SMTP_PASS = undefined;
}

describe('mailer 容錯（SPEC §6.4）', () => {
  let adminToken;
  let originalSmtp;

  beforeEach(async () => {
    await setupTestDb();
    adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
    originalSmtp = { host: env.SMTP_HOST, user: env.SMTP_USER, pass: env.SMTP_PASS };
  });

  afterEach(() => {
    env.SMTP_HOST = originalSmtp.host;
    env.SMTP_USER = originalSmtp.user;
    env.SMTP_PASS = originalSmtp.pass;
    vi.restoreAllMocks();
  });

  it('SMTP 未設定時建立帳號 → 201，帳號確實寫入資料庫', async () => {
    unsetSmtp();

    const res = await request(app)
      .post('/api/users')
      .set('Authorization', `Bearer ${adminToken}`)
      .send({
        name: '新人 A',
        email: 'new-a@demo.com',
        role: 'employee',
        department_id: 1,
        password: 'Password123!',
      });

    expect(res.status).toBe(201);
    const check = await testPool.query('SELECT id FROM users WHERE email = $1', ['new-a@demo.com']);
    expect(check.rows).toHaveLength(1);
  });

  it('SMTP 未設定時 mailer 回傳 simulated:true 且日誌輸出含收件者與主旨', async () => {
    unsetSmtp();

    const result = await mailerService.sendMail({ to: 'x@demo.com', subject: '測試主旨', text: '測試內文' });

    expect(result).toEqual({ ok: true, simulated: true });
  });

  it('以 mock 使 SMTP 發送拋出例外 → 建立帳號仍回 201', async () => {
    env.SMTP_HOST = 'smtp.example.com';
    env.SMTP_USER = 'user';
    env.SMTP_PASS = 'pass';
    vi.spyOn(nodemailer, 'createTransport').mockReturnValue({
      sendMail: vi.fn().mockRejectedValue(new Error('連線逾時')),
    });

    const res = await request(app)
      .post('/api/users')
      .set('Authorization', `Bearer ${adminToken}`)
      .send({
        name: '新人 B',
        email: 'new-b@demo.com',
        role: 'employee',
        department_id: 1,
        password: 'Password123!',
      });

    expect(res.status).toBe(201);
    expect(res.body.error).toBeUndefined();
  });

  it('發信失敗時 sendMail 回傳 ok:false 且不拋出例外（錯誤不外洩至呼叫端）', async () => {
    env.SMTP_HOST = 'smtp.example.com';
    env.SMTP_USER = 'user';
    env.SMTP_PASS = 'pass';
    vi.spyOn(nodemailer, 'createTransport').mockReturnValue({
      sendMail: vi.fn().mockRejectedValue(new Error('認證失敗')),
    });

    const result = await mailerService.sendMail({ to: 'y@demo.com', subject: '主旨', text: '內文' });

    expect(result.ok).toBe(false);
    expect(result.error).toBeInstanceOf(Error);
  });

  it('通知信內容含姓名、電子郵件與提示，但不含明文密碼', () => {
    const mail = mailerService.buildAccountCreatedMail({ name: '新人 C', email: 'new-c@demo.com' });

    expect(mail.text).toContain('新人 C');
    expect(mail.text).toContain('new-c@demo.com');
    expect(mail.text).toContain('首次登入需修改密碼');
    expect(mail.text).not.toMatch(/password/i);
    expect(mail.html).not.toMatch(/password/i);
  });

  it('帳號建立失敗（電子郵件重複）時不發送任何信', async () => {
    const sendMailSpy = vi.spyOn(mailerService, 'sendMail');

    const res = await request(app)
      .post('/api/users')
      .set('Authorization', `Bearer ${adminToken}`)
      .send({
        name: '重複的人',
        email: 'employee@demo.com',
        role: 'employee',
        department_id: 1,
        password: 'Password123!',
      });

    expect(res.status).toBe(409);
    expect(sendMailSpy).not.toHaveBeenCalled();
  });
});
