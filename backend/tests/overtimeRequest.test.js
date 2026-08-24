import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('POST /api/overtime-requests', () => {
  let employeeToken;

  beforeEach(async () => {
    await setupTestDb();
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
  });

  it('建立加班申請成功回 201，hours 為區間長度，status 為 pending', async () => {
    const res = await request(app)
      .post('/api/overtime-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        start_time: '2026-01-10T18:00:00+08:00',
        end_time: '2026-01-10T20:00:00+08:00',
        reason: '專案上線前準備',
      });

    expect(res.status).toBe(201);
    expect(Number(res.body.request.hours)).toBe(2);
    expect(res.body.request.status).toBe('pending');
  });

  it('加班時數不扣除週末：週六 09:00–13:00 → hours 為 4', async () => {
    const res = await request(app)
      .post('/api/overtime-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        start_time: '2026-01-10T09:00:00+08:00', // 2026-01-10 為週六
        end_time: '2026-01-10T13:00:00+08:00',
        reason: '假日支援上線',
      });

    expect(res.status).toBe(201);
    expect(Number(res.body.request.hours)).toBe(4);
  });

  it('結束時間早於或等於開始時間 → 400', async () => {
    const res = await request(app)
      .post('/api/overtime-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        start_time: '2026-01-10T20:00:00+08:00',
        end_time: '2026-01-10T18:00:00+08:00',
        reason: '加班',
      });

    expect(res.status).toBe(400);
  });

  it('開始時間非整點或半點（09:15）→ 400', async () => {
    const res = await request(app)
      .post('/api/overtime-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        start_time: '2026-01-10T18:15:00+08:00',
        end_time: '2026-01-10T20:00:00+08:00',
        reason: '加班',
      });

    expect(res.status).toBe(400);
  });

  it('結束時間非整點或半點（20:45）→ 400', async () => {
    const res = await request(app)
      .post('/api/overtime-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        start_time: '2026-01-10T18:00:00+08:00',
        end_time: '2026-01-10T20:45:00+08:00',
        reason: '加班',
      });

    expect(res.status).toBe(400);
  });

  it('半點時間（18:30–20:30）→ 201 通過驗證', async () => {
    const res = await request(app)
      .post('/api/overtime-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        start_time: '2026-01-10T18:30:00+08:00',
        end_time: '2026-01-10T20:30:00+08:00',
        reason: '加班',
      });

    expect(res.status).toBe(201);
    expect(Number(res.body.request.hours)).toBe(2);
  });

  it('缺少加班事由 → 400', async () => {
    const res = await request(app)
      .post('/api/overtime-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        start_time: '2026-01-10T18:00:00+08:00',
        end_time: '2026-01-10T20:00:00+08:00',
      });

    expect(res.status).toBe(400);
  });
});
