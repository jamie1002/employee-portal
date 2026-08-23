import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import jwt from 'jsonwebtoken';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

describe('POST /api/auth/login', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('正確帳密回 200，回應含 token 與使用者資訊且不含 password_hash', async () => {
    const res = await request(app)
      .post('/api/auth/login')
      .send({ email: 'employee@demo.com', password: 'Employee123!' });

    expect(res.status).toBe(200);
    expect(res.body.token).toBeTruthy();
    expect(res.body.user).toMatchObject({
      email: 'employee@demo.com',
      role: 'employee',
      is_first_login: false,
    });
    expect(res.body.user.password_hash).toBeUndefined();
    expect(JSON.stringify(res.body)).not.toMatch(/password_hash/);
  });

  it('密碼錯誤回 401', async () => {
    const res = await request(app)
      .post('/api/auth/login')
      .send({ email: 'employee@demo.com', password: 'WrongPassword1' });

    expect(res.status).toBe(401);
  });

  it('帳號不存在回 401，且訊息與密碼錯誤情境字串完全相同', async () => {
    const wrongPasswordRes = await request(app)
      .post('/api/auth/login')
      .send({ email: 'employee@demo.com', password: 'WrongPassword1' });

    const noSuchUserRes = await request(app)
      .post('/api/auth/login')
      .send({ email: 'nobody@demo.com', password: 'WrongPassword1' });

    expect(noSuchUserRes.status).toBe(401);
    expect(noSuchUserRes.body.error.message).toBe(wrongPasswordRes.body.error.message);
  });

  it('缺少 email 或 password 回 400', async () => {
    const missingEmail = await request(app).post('/api/auth/login').send({ password: 'x' });
    const missingPassword = await request(app).post('/api/auth/login').send({ email: 'employee@demo.com' });

    expect(missingEmail.status).toBe(400);
    expect(missingPassword.status).toBe(400);
  });

  it('以大寫電子郵件登入成功（大小寫不敏感）', async () => {
    const res = await request(app)
      .post('/api/auth/login')
      .send({ email: 'EMPLOYEE@DEMO.COM', password: 'Employee123!' });

    expect(res.status).toBe(200);
  });

  it('解碼 token 驗證 payload 僅含 id、role、department_id 與標準時間欄位', async () => {
    const res = await request(app)
      .post('/api/auth/login')
      .send({ email: 'employee@demo.com', password: 'Employee123!' });

    const decoded = jwt.decode(res.body.token);
    expect(Object.keys(decoded).sort()).toEqual(['department_id', 'exp', 'iat', 'id', 'role'].sort());
  });

  it('以偽造簽章的 token 呼叫 /me 回 401；以人工簽發的過期 token 呼叫 /me 回 401', async () => {
    const forgedToken = jwt.sign({ id: 3, role: 'employee', department_id: 1 }, 'wrong-secret');
    const forgedRes = await request(app).get('/api/auth/me').set('Authorization', `Bearer ${forgedToken}`);
    expect(forgedRes.status).toBe(401);

    const expiredToken = jwt.sign(
      { id: 3, role: 'employee', department_id: 1 },
      process.env.JWT_SECRET,
      { expiresIn: -10 }
    );
    const expiredRes = await request(app).get('/api/auth/me').set('Authorization', `Bearer ${expiredToken}`);
    expect(expiredRes.status).toBe(401);
  });

  it('GET /api/auth/me 未帶 token 回 401；Authorization 格式錯誤回 401', async () => {
    const noTokenRes = await request(app).get('/api/auth/me');
    expect(noTokenRes.status).toBe(401);

    const badFormatRes = await request(app)
      .get('/api/auth/me')
      .set('Authorization', 'some-token-without-bearer-prefix');
    expect(badFormatRes.status).toBe(401);
  });

  it('token 有效但使用者已從資料庫刪除 → 回 401', async () => {
    const loginRes = await request(app)
      .post('/api/auth/login')
      .send({ email: 'employee@demo.com', password: 'Employee123!' });
    await testPool.query('DELETE FROM users WHERE email = $1', ['employee@demo.com']);

    const res = await request(app).get('/api/auth/me').set('Authorization', `Bearer ${loginRes.body.token}`);
    expect(res.status).toBe(401);
  });
});
