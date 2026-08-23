import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('POST /api/attendance/punch-in', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('首次上班打卡回 201 並建立紀錄', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(201);
    expect(res.body.attendance.punch_in_time).toBeTruthy();
    expect(['normal', 'late']).toContain(res.body.attendance.status);
  });

  it('重複上班打卡回 409（非 500），且原 punch_in_time 未被覆蓋', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const first = await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);
    const firstPunchInTime = first.body.attendance.punch_in_time;

    const second = await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);
    expect(second.status).toBe(409);

    const check = await testPool.query(
      `SELECT punch_in_time FROM attendances WHERE user_id = 3 ORDER BY id DESC LIMIT 1`
    );
    expect(new Date(check.rows[0].punch_in_time).toISOString()).toBe(
      new Date(firstPunchInTime).toISOString()
    );
  });

  it('未帶 token 打卡回 401', async () => {
    const res = await request(app).post('/api/attendance/punch-in');
    expect(res.status).toBe(401);
  });

  it('請求主體夾帶他人 user_id → 紀錄仍寫在 token 對應的使用者身上', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/attendance/punch-in')
      .set('Authorization', `Bearer ${token}`)
      .send({ user_id: 1 });

    expect(res.status).toBe(201);
    const check = await testPool.query(`SELECT user_id FROM attendances WHERE id = $1`, [
      res.body.attendance.id,
    ]);
    expect(check.rows[0].user_id).toBe(3);
  });

  it('並行送出兩次上班打卡（Promise.all）→ 恰好一筆成功、一筆 409', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const [first, second] = await Promise.all([
      request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`),
      request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`),
    ]);

    const statuses = [first.status, second.status].sort();
    expect(statuses).toEqual([201, 409]);

    const count = await testPool.query(
      `SELECT COUNT(*)::int AS count FROM attendances
       WHERE user_id = 3 AND punch_date = (now() AT TIME ZONE 'Asia/Taipei')::date`
    );
    expect(count.rows[0].count).toBe(1);
  });

  it('UTC 23:30 打卡 → punch_date 為台北時區的隔日', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-03-04T23:30:00.000Z'));

    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);

    expect(res.body.attendance.punch_date).toBe('2026-03-05');
  });

  it('UTC 15:30 打卡 → punch_date 為台北時區的同日', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-03-04T15:30:00.000Z'));

    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);

    expect(res.body.attendance.punch_date).toBe('2026-03-04');
  });

  it('punch_date 與 (now() AT TIME ZONE Asia/Taipei)::date 一致', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).post('/api/attendance/punch-in').set('Authorization', `Bearer ${token}`);

    const expected = await testPool.query(
      `SELECT to_char((now() AT TIME ZONE 'Asia/Taipei')::date, 'YYYY-MM-DD') AS today`
    );
    expect(res.body.attendance.punch_date).toBe(expected.rows[0].today);
  });
});
