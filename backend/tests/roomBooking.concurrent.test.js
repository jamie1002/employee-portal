import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';
import * as roomBookingRepository from '../src/repositories/roomBooking.repository.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

// 並行正確性由資料庫排除約束保證，而非應用層預檢（見 design 決策 1）。
// Promise.all 不保證兩個請求真正同時抵達資料庫，斷言的重點是「不會兩筆都成功」，
// 而非依賴時序製造出競態（見 design 的 Risks / Trade-offs）。
describe('並行預約的正確性保證', () => {
  let employeeToken;
  let managerToken;

  beforeEach(async () => {
    await setupTestDb();
    await testPool.query('DELETE FROM room_bookings');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('同時送出兩筆同場地同時段的預約 → 恰好一筆 201、一筆 409，資料庫僅一筆 confirmed，皆無 500', async () => {
    const submit = (token) =>
      request(app)
        .post('/api/room-bookings')
        .set('Authorization', `Bearer ${token}`)
        .send({
          room_id: 3,
          title: '搶場地',
          start_time: '2026-02-01T09:00:00+08:00',
          end_time: '2026-02-01T10:00:00+08:00',
        });

    const [resA, resB] = await Promise.all([submit(employeeToken), submit(managerToken)]);
    const statuses = [resA.status, resB.status].sort((a, b) => a - b);

    expect(statuses).toEqual([201, 409]);
    expect(statuses.some((status) => status >= 500)).toBe(false);

    const countRes = await testPool.query(
      `SELECT COUNT(*)::int AS count FROM room_bookings WHERE room_id = 3 AND status = 'confirmed'`
    );
    expect(countRes.rows[0].count).toBe(1);
  });

  it('繞過應用層預檢直接觸發資料庫排除約束（23P01）→ 仍回 409 而非 500', async () => {
    const firstRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 4,
        title: '既有預約',
        start_time: '2026-02-02T09:00:00+08:00',
        end_time: '2026-02-02T10:00:00+08:00',
      });
    expect(firstRes.status).toBe(201);

    // 以 mock 使 findConflicts 回空陣列，模擬應用層預檢未攔截的情形，
    // 驗證真正的正確性保證來自資料庫排除約束而非應用層（見 design 決策 1）。
    vi.spyOn(roomBookingRepository, 'findConflicts').mockResolvedValue([]);

    const secondRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${managerToken}`)
      .send({
        room_id: 4,
        title: '繞過預檢的重複預約',
        start_time: '2026-02-02T09:00:00+08:00',
        end_time: '2026-02-02T10:00:00+08:00',
      });

    expect(secondRes.status).toBe(409);
  });
});
