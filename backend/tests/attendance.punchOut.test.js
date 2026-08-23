import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('POST /api/attendance/punch-out', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('正常下班打卡回 200 並寫入 work_hours', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);

    const res = await request(app).post('/api/attendance/punch-out').set('Authorization', `Bearer ${token}`);
    expect(res.status).toBe(200);
    expect(res.body.attendance.punch_out_time).toBeTruthy();
    expect(res.body.attendance.work_hours).not.toBeNull();
  });

  it('尚未上班即下班 → 400', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).post('/api/attendance/punch-out').set('Authorization', `Bearer ${token}`);
    expect(res.status).toBe(400);
  });

  it('重複下班打卡 → 409', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);
    await request(app).post('/api/attendance/punch-out').set('Authorization', `Bearer ${token}`);

    const res = await request(app).post('/api/attendance/punch-out').set('Authorization', `Bearer ${token}`);
    expect(res.status).toBe(409);
  });

  it('上班 09:00:00、下班 18:30:00 → work_hours 為 9.50', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-03-04T01:00:00.000Z')); // 台北 09:00:00

    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);

    vi.setSystemTime(new Date('2026-03-04T10:30:00.000Z')); // 台北 18:30:00
    // 跳躍 9.5 小時後原 token（8 小時效期）已過期，重新登入取得有效 token 才能打下班卡。
    const freshToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/attendance/punch-out')
      .set('Authorization', `Bearer ${freshToken}`);

    expect(res.body.attendance.work_hours).toBe('9.50');
  });
});
