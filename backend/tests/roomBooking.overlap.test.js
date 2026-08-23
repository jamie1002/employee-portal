import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

const BASE_DATE = '2026-01-10';

function iso(hhmm) {
  return `${BASE_DATE}T${hhmm}:00+08:00`;
}

// 以既有預約 09:00–11:00 為基準，涵蓋六種重疊拓撲 + 首尾相接必須放行的兩種情境
// （見 design 決策 2：半開區間 '[)' 讓首尾相接不算衝突）。
describe('POST /api/room-bookings — 時段重疊拓撲', () => {
  let employeeToken;

  beforeEach(async () => {
    await setupTestDb();
    await testPool.query('DELETE FROM room_bookings');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');

    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ room_id: 1, title: '既有預約', start_time: iso('09:00'), end_time: iso('11:00') });
    expect(res.status).toBe(201);
  });

  it.each([
    ['完全相同的時段', '09:00', '11:00', 409],
    ['新時段被既有時段包含', '09:30', '10:30', 409],
    ['新時段包含既有時段', '08:00', '12:00', 409],
    ['新時段搭到既有時段前緣', '08:00', '10:00', 409],
    ['新時段搭到既有時段後緣', '10:00', '12:00', 409],
    ['首尾相接（緊接在後）', '11:00', '12:00', 201],
    ['首尾相接（緊接在前）', '08:00', '09:00', 201],
  ])('%s：%s–%s → %i', async (_label, start, end, expectedStatus) => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ room_id: 1, title: '新預約', start_time: iso(start), end_time: iso(end) });

    expect(res.status).toBe(expectedStatus);
  });

  it('不同場地同時段 → 201（衝突判定以場地為範圍）', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ room_id: 2, title: '不同場地', start_time: iso('09:00'), end_time: iso('11:00') });

    expect(res.status).toBe(201);
  });

  it('既有預約為 cancelled 時，同時段預約 → 201', async () => {
    await testPool.query(`UPDATE room_bookings SET status = 'cancelled' WHERE room_id = 1`);

    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ room_id: 1, title: '重新預約', start_time: iso('09:00'), end_time: iso('11:00') });

    expect(res.status).toBe(201);
  });

  it('409 回應內容包含衝突的開始時間、結束時間與預約人姓名', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ room_id: 1, title: '衝突預約', start_time: iso('09:30'), end_time: iso('10:30') });

    expect(res.status).toBe(409);
    expect(res.body.error.message).toContain('09:00');
    expect(res.body.error.message).toContain('11:00');
    expect(res.body.error.message).toContain('一般員工');
  });
});
