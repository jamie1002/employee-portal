import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('GET /api/attendance/me', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('僅回傳本人紀錄，依日期由新到舊排序', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).get('/api/attendance/me').set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(res.body.records.length).toBeGreaterThan(0);
    for (const record of res.body.records) {
      expect(record.user_id).toBe(3);
    }
    const dates = res.body.records.map((r) => r.punch_date);
    const sorted = [...dates].sort().reverse();
    expect(dates).toEqual(sorted);
  });

  it('日期區間與分頁參數正確生效，回應含總筆數', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const unpaged = await request(app).get('/api/attendance/me').set('Authorization', `Bearer ${token}`);
    const totalCount = unpaged.body.total;
    expect(totalCount).toBeGreaterThan(2);

    const res = await request(app)
      .get('/api/attendance/me')
      .query({ page: 1, page_size: 2 })
      .set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(res.body.records).toHaveLength(2);
    expect(res.body.total).toBe(totalCount);

    const allDates = unpaged.body.records.map((r) => r.punch_date);
    const rangeRes = await request(app)
      .get('/api/attendance/me')
      .query({ start_date: allDates[allDates.length - 1], end_date: allDates[allDates.length - 1] })
      .set('Authorization', `Bearer ${token}`);
    expect(rangeRes.body.records).toHaveLength(1);
    expect(rangeRes.body.records[0].punch_date).toBe(allDates[allDates.length - 1]);
  });

  it('查詢參數帶他人 user_id → 仍僅回傳本人紀錄', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .get('/api/attendance/me')
      .query({ user_id: 1 })
      .set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    for (const record of res.body.records) {
      expect(record.user_id).toBe(3);
    }
  });
});

describe('GET /api/attendance/today', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('當日無紀錄 → 回 200 且 has_punched_in 為 false', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).get('/api/attendance/today').set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(res.body.attendance.has_punched_in).toBe(false);
    expect(res.body.attendance.has_punched_out).toBe(false);
  });
});

describe('GET /api/attendance', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('admin 呼叫 → 200 且含姓名與部門名稱', async () => {
    const token = await loginAndGetToken('admin@demo.com', 'Admin123!');
    const res = await request(app).get('/api/attendance').set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(res.body.records.length).toBeGreaterThan(0);
    expect(res.body.records[0]).toHaveProperty('user_name');
    expect(res.body.records[0]).toHaveProperty('department_name');
  });

  it('依 user_id 或 department_id 篩選', async () => {
    const token = await loginAndGetToken('admin@demo.com', 'Admin123!');
    const res = await request(app)
      .get('/api/attendance')
      .query({ user_id: 3 })
      .set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    for (const record of res.body.records) {
      expect(record.user_id).toBe(3);
    }
  });

  it('employee 與 manager 呼叫 → 403', async () => {
    const employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');

    const employeeRes = await request(app).get('/api/attendance').set('Authorization', `Bearer ${employeeToken}`);
    const managerRes = await request(app).get('/api/attendance').set('Authorization', `Bearer ${managerToken}`);

    expect(employeeRes.status).toBe(403);
    expect(managerRes.status).toBe(403);
  });
});
