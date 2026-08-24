import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('POST /api/punch-requests', () => {
  let employeeToken;
  let managerToken;

  beforeEach(async () => {
    await setupTestDb();
    // 種子資料已含一筆 employee 的待審補打卡申請，清空以利本檔案斷言清單內容的確定性。
    await testPool.query('DELETE FROM punch_requests');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
  });

  it("type='in' 建立成功回 201，status 為 pending", async () => {
    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        reason: '忘記打卡',
      });

    expect(res.status).toBe(201);
    expect(res.body.request.status).toBe('pending');
    expect(res.body.request.user_id).toBe(3);
  });

  it("type='in' 未提供 requested_in_time → 400", async () => {
    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ type: 'in', target_date: '2026-01-10', reason: '忘記打卡' });

    expect(res.status).toBe(400);
  });

  it("type='both' 僅提供其一 → 400", async () => {
    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'both',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        reason: '忘記打卡',
      });

    expect(res.status).toBe(400);
  });

  it('target_date 為未來 → 400', async () => {
    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2099-01-01',
        requested_in_time: '2099-01-01T09:00:00+08:00',
        reason: '忘記打卡',
      });

    expect(res.status).toBe(400);
  });

  it("type='both' 且 out 早於 in → 400", async () => {
    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'both',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T18:00:00+08:00',
        requested_out_time: '2026-01-10T09:00:00+08:00',
        reason: '忘記打卡',
      });

    expect(res.status).toBe(400);
  });

  it('缺少 reason → 400', async () => {
    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ type: 'in', target_date: '2026-01-10', requested_in_time: '2026-01-10T09:00:00+08:00' });

    expect(res.status).toBe(400);
  });

  it('請求主體夾帶他人 user_id → 申請單仍屬 token 對應的使用者', async () => {
    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        reason: '忘記打卡',
        user_id: 1,
      });

    expect(res.status).toBe(201);
    expect(res.body.request.user_id).toBe(3);
  });

  it('同一天已有 pending 補打卡申請 → 再次申請（不同類型）回 409', async () => {
    await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'both',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        requested_out_time: '2026-01-10T18:00:00+08:00',
        reason: '不上下班卡',
      });

    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:05:00+08:00',
        reason: '又想補上班卡',
      });

    expect(res.status).toBe(409);
    expect(res.body.error.code).toBe('DUPLICATE_PUNCH_REQUEST');
  });

  it('同一天的申請被駁回後 → 可以重新送出', async () => {
    const createRes = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        reason: '忘記打卡',
      });

    await request(app)
      .patch(`/api/punch-requests/${createRes.body.request.id}/review`)
      .set('Authorization', `Bearer ${managerToken}`)
      .send({ action: 'reject', review_note: '證據不足' });

    const res = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        reason: '補齊證據重新申請',
      });

    expect(res.status).toBe(201);
  });

  it('GET /api/punch-requests/me 僅回傳本人申請，帶他人 user_id 參數無效', async () => {
    await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        reason: '忘記打卡',
      });

    const res = await request(app)
      .get('/api/punch-requests/me')
      .query({ user_id: 1 })
      .set('Authorization', `Bearer ${employeeToken}`);

    expect(res.status).toBe(200);
    expect(res.body.requests.every((r) => r.user_id === 3)).toBe(true);
  });

  it('status 篩選正確；已審核的申請回應含審核者姓名、reviewed_at、review_note', async () => {
    const createRes = await request(app)
      .post('/api/punch-requests')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        type: 'in',
        target_date: '2026-01-10',
        requested_in_time: '2026-01-10T09:00:00+08:00',
        reason: '忘記打卡',
      });
    const id = createRes.body.request.id;

    await request(app)
      .patch(`/api/punch-requests/${id}/review`)
      .set('Authorization', `Bearer ${managerToken}`)
      .send({ action: 'reject', review_note: '證明文件不足' });

    const pendingRes = await request(app)
      .get('/api/punch-requests/me')
      .query({ status: 'pending' })
      .set('Authorization', `Bearer ${employeeToken}`);
    expect(pendingRes.body.requests).toEqual([]);

    const rejectedRes = await request(app)
      .get('/api/punch-requests/me')
      .query({ status: 'rejected' })
      .set('Authorization', `Bearer ${employeeToken}`);
    expect(rejectedRes.body.requests).toHaveLength(1);
    expect(rejectedRes.body.requests[0].reviewer_name).toBe('部門主管');
    expect(rejectedRes.body.requests[0].reviewed_at).toBeTruthy();
    expect(rejectedRes.body.requests[0].review_note).toBe('證明文件不足');
  });
});
