import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('國定假日管理', () => {
  let adminToken;
  let employeeToken;

  beforeEach(async () => {
    await setupTestDb();
    adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
  });

  it('GET /api/holidays → 200，任何已登入角色皆可查（種子已含 2026 年 15 筆）', async () => {
    const res = await request(app).get('/api/holidays').set('Authorization', `Bearer ${employeeToken}`);
    expect(res.status).toBe(200);
    expect(res.body.holidays).toHaveLength(15);
    expect(res.body.holidays.some((h) => h.holiday_date === '2026-05-01' && h.name === '勞動節')).toBe(true);
  });

  it('GET /api/holidays 未帶 token → 401', async () => {
    const res = await request(app).get('/api/holidays');
    expect(res.status).toBe(401);
  });

  it('admin 新增國定假日 → 201', async () => {
    const res = await request(app)
      .post('/api/holidays')
      .set('Authorization', `Bearer ${adminToken}`)
      .send({ holiday_date: '2027-01-01', name: '元旦（2027）' });

    expect(res.status).toBe(201);
    expect(res.body.holiday.holiday_date).toBe('2027-01-01');
  });

  it('新增重複日期 → 409', async () => {
    const res = await request(app)
      .post('/api/holidays')
      .set('Authorization', `Bearer ${adminToken}`)
      .send({ holiday_date: '2026-05-01', name: '重複的勞動節' });

    expect(res.status).toBe(409);
  });

  it('employee 新增國定假日 → 403', async () => {
    const res = await request(app)
      .post('/api/holidays')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ holiday_date: '2027-01-01', name: '元旦（2027）' });

    expect(res.status).toBe(403);
  });

  it('admin 刪除國定假日 → 204，之後查不到', async () => {
    const res = await request(app)
      .delete('/api/holidays/2026-05-01')
      .set('Authorization', `Bearer ${adminToken}`);
    expect(res.status).toBe(204);

    const listRes = await request(app).get('/api/holidays').set('Authorization', `Bearer ${adminToken}`);
    expect(listRes.body.holidays.some((h) => h.holiday_date === '2026-05-01')).toBe(false);
  });

  it('刪除不存在的日期 → 404', async () => {
    const res = await request(app)
      .delete('/api/holidays/2099-12-31')
      .set('Authorization', `Bearer ${adminToken}`);
    expect(res.status).toBe(404);
  });

  it('employee 刪除國定假日 → 403', async () => {
    const res = await request(app)
      .delete('/api/holidays/2026-05-01')
      .set('Authorization', `Bearer ${employeeToken}`);
    expect(res.status).toBe(403);
  });
});
