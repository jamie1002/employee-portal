import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

const EMPLOYEE_EMAIL = 'employee@demo.com';
const EMPLOYEE_OLD_PASSWORD = 'Employee123!';
const NEW_PASSWORD = 'NewPass456!';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('POST /api/auth/change-password', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('修改成功回 200', async () => {
    const token = await loginAndGetToken(EMPLOYEE_EMAIL, EMPLOYEE_OLD_PASSWORD);

    const res = await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: NEW_PASSWORD });

    expect(res.status).toBe(200);
  });

  it('修改後直接查資料庫，確認 password_hash 已變更且 is_first_login 為 false', async () => {
    const before = await testPool.query('SELECT password_hash FROM users WHERE email = $1', [EMPLOYEE_EMAIL]);
    const token = await loginAndGetToken(EMPLOYEE_EMAIL, EMPLOYEE_OLD_PASSWORD);

    await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: NEW_PASSWORD });

    const after = await testPool.query(
      'SELECT password_hash, is_first_login FROM users WHERE email = $1',
      [EMPLOYEE_EMAIL]
    );
    expect(after.rows[0].password_hash).not.toBe(before.rows[0].password_hash);
    expect(after.rows[0].is_first_login).toBe(false);
  });

  it('修改後以舊密碼登入 → 401', async () => {
    const token = await loginAndGetToken(EMPLOYEE_EMAIL, EMPLOYEE_OLD_PASSWORD);
    await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: NEW_PASSWORD });

    const res = await request(app)
      .post('/api/auth/login')
      .send({ email: EMPLOYEE_EMAIL, password: EMPLOYEE_OLD_PASSWORD });
    expect(res.status).toBe(401);
  });

  it('修改後以新密碼登入 → 200，且回傳的 is_first_login 為 false', async () => {
    const token = await loginAndGetToken(EMPLOYEE_EMAIL, EMPLOYEE_OLD_PASSWORD);
    await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: NEW_PASSWORD });

    const res = await request(app)
      .post('/api/auth/login')
      .send({ email: EMPLOYEE_EMAIL, password: NEW_PASSWORD });
    expect(res.status).toBe(200);
    expect(res.body.user.is_first_login).toBe(false);
  });

  it('舊密碼錯誤 → 401，且資料庫中的 password_hash 未變更', async () => {
    const before = await testPool.query('SELECT password_hash FROM users WHERE email = $1', [EMPLOYEE_EMAIL]);
    const token = await loginAndGetToken(EMPLOYEE_EMAIL, EMPLOYEE_OLD_PASSWORD);

    const res = await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: 'CompletelyWrong1', newPassword: NEW_PASSWORD });

    expect(res.status).toBe(401);
    const after = await testPool.query('SELECT password_hash FROM users WHERE email = $1', [EMPLOYEE_EMAIL]);
    expect(after.rows[0].password_hash).toBe(before.rows[0].password_hash);
  });

  it('新密碼少於 8 碼 → 400；新密碼僅有英文字母無數字 → 400', async () => {
    const token = await loginAndGetToken(EMPLOYEE_EMAIL, EMPLOYEE_OLD_PASSWORD);

    const tooShort = await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: 'Ab1' });
    expect(tooShort.status).toBe(400);

    const noDigit = await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: 'OnlyLetters' });
    expect(noDigit.status).toBe(400);
  });

  it('新密碼與目前密碼相同 → 400', async () => {
    const token = await loginAndGetToken(EMPLOYEE_EMAIL, EMPLOYEE_OLD_PASSWORD);

    const res = await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${token}`)
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: EMPLOYEE_OLD_PASSWORD });

    expect(res.status).toBe(400);
  });

  it('未帶 token → 401', async () => {
    const res = await request(app)
      .post('/api/auth/change-password')
      .send({ oldPassword: EMPLOYEE_OLD_PASSWORD, newPassword: NEW_PASSWORD });

    expect(res.status).toBe(401);
  });
});
