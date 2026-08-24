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

  it('上班 09:00:00、下班 18:30:00 → 扣 1 小時午休後正常工時滿 8 小時即封頂，work_hours 為 8.00', async () => {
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

    // 09:00 上班、表定 09:00–18:00 扣 1 小時午休 = 8 小時正常工時，18:00 已達標；
    // 18:30 下班超過的 30 分鐘不計入 work_hours（需另外送加班申請才算數）。
    expect(res.body.attendance.work_hours).toBe('8.00');
  });

  it('彈性工時：09:10 上班（寬限內仍正常）→ 正常工時結束 18:10、加班需從 18:40 起算', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-03-04T01:10:00.000Z')); // 台北 09:10:00

    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const punchInRes = await request(app)
      .post('/api/attendance/punch-in')
      .set('Authorization', `Bearer ${token}`);
    expect(punchInRes.body.attendance.status).toBe('normal');

    vi.setSystemTime(new Date('2026-03-04T10:20:00.000Z')); // 台北 18:20:00
    const freshToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/attendance/punch-out')
      .set('Authorization', `Bearer ${freshToken}`);

    // 09:10 + 8 小時（扣 12:00–13:00 午休）= 18:10 為正常工時結束；18:20 下班已超過，
    // work_hours 封頂在 18:10（= 8 小時）；加班需從 18:10 + 30 分鐘 = 18:40 才起算。
    expect(res.body.attendance.work_hours).toBe('8.00');
    expect(res.body.attendance.overtime_eligible_start).toBe('2026-03-04T10:40:00.000Z');
  });

  it('提早下班（未滿 8 小時）→ work_hours 反映實際有效工時，不封頂也不虛增', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-03-04T01:00:00.000Z')); // 台北 09:00:00

    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);

    vi.setSystemTime(new Date('2026-03-04T07:00:00.000Z')); // 台北 15:00:00
    const freshToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/attendance/punch-out')
      .set('Authorization', `Bearer ${freshToken}`);

    // 09:00–15:00 共 6 小時，扣掉 12:00–13:00 午休 1 小時 = 5 小時。
    expect(res.body.attendance.work_hours).toBe('5.00');
  });
});
