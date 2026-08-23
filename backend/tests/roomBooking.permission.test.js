import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('room-bookings：建立驗證、查詢與取消／強制釋放權限', () => {
  let employeeToken;
  let managerToken;
  let adminToken;

  beforeEach(async () => {
    await setupTestDb();
    await testPool.query('DELETE FROM room_bookings');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
    adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
  });

  it('預約成功回 201，user_id 為 token 對應使用者', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '團隊會議',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });

    expect(res.status).toBe(201);
    expect(res.body.booking.user_id).toBe(3);
  });

  it('請求主體夾帶他人 user_id → 預約仍歸屬 token 使用者', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '團隊會議',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
        user_id: 1,
      });

    expect(res.status).toBe(201);
    expect(res.body.booking.user_id).toBe(3);
  });

  it('缺少必填欄位 → 400', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ room_id: 1, title: '團隊會議' });

    expect(res.status).toBe(400);
  });

  it('end_time 早於 start_time → 400', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '團隊會議',
        start_time: '2026-03-05T10:00:00+08:00',
        end_time: '2026-03-05T09:00:00+08:00',
      });

    expect(res.status).toBe(400);
  });

  it('跨日預約 → 400', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '跨日',
        start_time: '2026-03-05T23:00:00+08:00',
        end_time: '2026-03-06T01:00:00+08:00',
      });

    expect(res.status).toBe(400);
  });

  it('room_id 不存在 → 404', async () => {
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 999,
        title: '不存在場地',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });

    expect(res.status).toBe(404);
  });

  it('GET /api/room-bookings?date= 回傳該日全部場地預約，含場地名稱與預約人姓名', async () => {
    await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '會議A',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });
    await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${managerToken}`)
      .send({
        room_id: 2,
        title: '會議B',
        start_time: '2026-03-05T11:00:00+08:00',
        end_time: '2026-03-05T12:00:00+08:00',
      });

    const res = await request(app)
      .get('/api/room-bookings')
      .query({ date: '2026-03-05' })
      .set('Authorization', `Bearer ${employeeToken}`);

    expect(res.status).toBe(200);
    expect(res.body.bookings).toHaveLength(2);
    expect(res.body.bookings[0].room_name).toBeTruthy();
    expect(res.body.bookings[0].booked_by_name).toBeTruthy();
  });

  it('帶 room_id 篩選正確；預設不含 cancelled 的預約', async () => {
    const createRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '會議A',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });
    await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${managerToken}`)
      .send({
        room_id: 2,
        title: '會議B',
        start_time: '2026-03-05T11:00:00+08:00',
        end_time: '2026-03-05T12:00:00+08:00',
      });

    await request(app)
      .patch(`/api/room-bookings/${createRes.body.booking.id}/cancel`)
      .set('Authorization', `Bearer ${employeeToken}`);

    const res = await request(app)
      .get('/api/room-bookings')
      .query({ date: '2026-03-05', room_id: 1 })
      .set('Authorization', `Bearer ${employeeToken}`);

    expect(res.status).toBe(200);
    expect(res.body.bookings).toEqual([]);
  });

  it('查無資料 → 200 空陣列', async () => {
    const res = await request(app)
      .get('/api/room-bookings')
      .query({ date: '2099-12-31' })
      .set('Authorization', `Bearer ${employeeToken}`);

    expect(res.status).toBe(200);
    expect(res.body.bookings).toEqual([]);
  });

  it('預約人取消自己的預約 → 200，status 為 cancelled', async () => {
    const createRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '會議A',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });

    const res = await request(app)
      .patch(`/api/room-bookings/${createRes.body.booking.id}/cancel`)
      .set('Authorization', `Bearer ${employeeToken}`);

    expect(res.status).toBe(200);
    expect(res.body.booking.status).toBe('cancelled');
  });

  it('employee 取消他人預約 → 403，狀態未變更', async () => {
    const createRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${managerToken}`)
      .send({
        room_id: 1,
        title: '主管的會議',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });

    const res = await request(app)
      .patch(`/api/room-bookings/${createRes.body.booking.id}/cancel`)
      .set('Authorization', `Bearer ${employeeToken}`);

    expect(res.status).toBe(403);

    const check = await testPool.query('SELECT status FROM room_bookings WHERE id = $1', [
      createRes.body.booking.id,
    ]);
    expect(check.rows[0].status).toBe('confirmed');
  });

  it('admin 取消他人預約 → 200', async () => {
    const createRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '員工的會議',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });

    const res = await request(app)
      .patch(`/api/room-bookings/${createRes.body.booking.id}/cancel`)
      .set('Authorization', `Bearer ${adminToken}`);

    expect(res.status).toBe(200);
  });

  it('admin DELETE → 200 且該列被移除；非 admin DELETE → 403', async () => {
    const createRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '員工的會議',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });
    const id = createRes.body.booking.id;

    const forbiddenRes = await request(app)
      .delete(`/api/room-bookings/${id}`)
      .set('Authorization', `Bearer ${employeeToken}`);
    expect(forbiddenRes.status).toBe(403);

    const res = await request(app)
      .delete(`/api/room-bookings/${id}`)
      .set('Authorization', `Bearer ${adminToken}`);
    expect(res.status).toBe(200);

    const check = await testPool.query('SELECT id FROM room_bookings WHERE id = $1', [id]);
    expect(check.rows).toHaveLength(0);
  });

  it('取消後同時段可重新預約 → 201', async () => {
    const createRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '會議A',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });

    await request(app)
      .patch(`/api/room-bookings/${createRes.body.booking.id}/cancel`)
      .set('Authorization', `Bearer ${employeeToken}`);

    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${managerToken}`)
      .send({
        room_id: 1,
        title: '新的會議',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });

    expect(res.status).toBe(201);
  });

  it('重複取消 → 409；取消不存在的 id → 404', async () => {
    const createRes = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 1,
        title: '會議A',
        start_time: '2026-03-05T09:00:00+08:00',
        end_time: '2026-03-05T10:00:00+08:00',
      });
    const id = createRes.body.booking.id;

    await request(app).patch(`/api/room-bookings/${id}/cancel`).set('Authorization', `Bearer ${employeeToken}`);

    const dupRes = await request(app)
      .patch(`/api/room-bookings/${id}/cancel`)
      .set('Authorization', `Bearer ${employeeToken}`);
    expect(dupRes.status).toBe(409);

    const missingRes = await request(app)
      .patch('/api/room-bookings/999999/cancel')
      .set('Authorization', `Bearer ${employeeToken}`);
    expect(missingRes.status).toBe(404);
  });
});
