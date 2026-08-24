import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import * as attendanceRepository from '../src/repositories/attendance.repository.js';
import { setupTestDb, testPool } from './helpers/db.js';

function taipei(dateTime) {
  return `${dateTime}+08:00`;
}

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

async function createPunchRequest(token, body) {
  const res = await request(app)
    .post('/api/punch-requests')
    .set('Authorization', `Bearer ${token}`)
    .send({ reason: '補打卡申請', ...body });
  return res.body.request;
}

async function approve(managerToken, id) {
  return request(app)
    .patch(`/api/punch-requests/${id}/review`)
    .set('Authorization', `Bearer ${managerToken}`)
    .send({ action: 'approve' });
}

async function reject(managerToken, id, review_note = '不核准') {
  return request(app)
    .patch(`/api/punch-requests/${id}/review`)
    .set('Authorization', `Bearer ${managerToken}`)
    .send({ action: 'reject', review_note });
}

async function insertAttendance({ userId = 3, punchDate, punchInTime, punchOutTime, status = 'normal', workHours = null }) {
  const res = await testPool.query(
    `INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
     VALUES ($1, $2, $3, $4, $5, $6)
     RETURNING id`,
    [userId, punchDate, punchInTime, punchOutTime, status, workHours]
  );
  return res.rows[0].id;
}

describe('補打卡核准的出勤覆蓋（SPEC §4.2 重點防線）', () => {
  let employeeToken;
  let managerToken;

  beforeEach(async () => {
    await setupTestDb();
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('目標日期已有出勤紀錄 → 核准回 200（非 500），既有紀錄被更新', async () => {
    await insertAttendance({
      punchDate: '2026-01-15',
      punchInTime: taipei('2026-01-15T09:05:00'),
      punchOutTime: taipei('2026-01-15T18:05:00'),
    });

    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-15',
      requested_in_time: taipei('2026-01-15T08:55:00'),
    });

    const res = await approve(managerToken, req.id);
    expect(res.status).toBe(200);

    const check = await testPool.query(
      `SELECT punch_in_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-15'`
    );
    expect(new Date(check.rows[0].punch_in_time).toISOString()).toBe(
      new Date(taipei('2026-01-15T08:55:00')).toISOString()
    );
  });

  it('目標日期無出勤紀錄 → 核准回 200，新增一筆紀錄', async () => {
    const req = await createPunchRequest(employeeToken, {
      type: 'both',
      target_date: '2026-01-16',
      requested_in_time: taipei('2026-01-16T09:00:00'),
      requested_out_time: taipei('2026-01-16T18:00:00'),
    });

    const res = await approve(managerToken, req.id);
    expect(res.status).toBe(200);

    const check = await testPool.query(
      `SELECT COUNT(*)::int AS count FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-16'`
    );
    expect(check.rows[0].count).toBe(1);
  });

  it('核准後查詢該 (user_id, punch_date) → 恰為一筆', async () => {
    await insertAttendance({
      punchDate: '2026-01-17',
      punchInTime: taipei('2026-01-17T09:00:00'),
      punchOutTime: null,
    });

    const req = await createPunchRequest(employeeToken, {
      type: 'out',
      target_date: '2026-01-17',
      requested_out_time: taipei('2026-01-17T18:00:00'),
    });
    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT COUNT(*)::int AS count FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-17'`
    );
    expect(check.rows[0].count).toBe(1);
  });

  it("type='in' 且該日已有 punch_out_time → 核准後 punch_out_time 仍然保留（COALESCE，最關鍵一項）", async () => {
    const existingOut = taipei('2026-01-18T18:10:00');
    await insertAttendance({
      punchDate: '2026-01-18',
      punchInTime: taipei('2026-01-18T09:25:00'),
      punchOutTime: existingOut,
      status: 'late',
    });

    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-18',
      requested_in_time: taipei('2026-01-18T09:00:00'),
    });

    const res = await approve(managerToken, req.id);
    expect(res.status).toBe(200);

    const check = await testPool.query(
      `SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-18'`
    );
    expect(new Date(check.rows[0].punch_in_time).toISOString()).toBe(
      new Date(taipei('2026-01-18T09:00:00')).toISOString()
    );
    expect(check.rows[0].punch_out_time).not.toBeNull();
    expect(new Date(check.rows[0].punch_out_time).toISOString()).toBe(new Date(existingOut).toISOString());
  });

  it("type='out' 且該日已有 punch_in_time → 核准後 punch_in_time 仍然保留", async () => {
    const existingIn = taipei('2026-01-19T09:05:00');
    await insertAttendance({
      punchDate: '2026-01-19',
      punchInTime: existingIn,
      punchOutTime: null,
    });

    const req = await createPunchRequest(employeeToken, {
      type: 'out',
      target_date: '2026-01-19',
      requested_out_time: taipei('2026-01-19T18:00:00'),
    });

    const res = await approve(managerToken, req.id);
    expect(res.status).toBe(200);

    const check = await testPool.query(
      `SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-19'`
    );
    expect(new Date(check.rows[0].punch_in_time).toISOString()).toBe(new Date(existingIn).toISOString());
    expect(new Date(check.rows[0].punch_out_time).toISOString()).toBe(
      new Date(taipei('2026-01-19T18:00:00')).toISOString()
    );
  });

  it("type='both' → 兩個時間皆被覆蓋", async () => {
    await insertAttendance({
      punchDate: '2026-01-20',
      punchInTime: taipei('2026-01-20T09:25:00'),
      punchOutTime: taipei('2026-01-20T17:00:00'),
      status: 'late',
    });

    const req = await createPunchRequest(employeeToken, {
      type: 'both',
      target_date: '2026-01-20',
      requested_in_time: taipei('2026-01-20T09:00:00'),
      requested_out_time: taipei('2026-01-20T18:00:00'),
    });

    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-20'`
    );
    expect(new Date(check.rows[0].punch_in_time).toISOString()).toBe(
      new Date(taipei('2026-01-20T09:00:00')).toISOString()
    );
    expect(new Date(check.rows[0].punch_out_time).toISOString()).toBe(
      new Date(taipei('2026-01-20T18:00:00')).toISOString()
    );
  });

  it('駁回補打卡 → 出勤紀錄完全未變更', async () => {
    const existingIn = taipei('2026-01-21T09:05:00');
    await insertAttendance({ punchDate: '2026-01-21', punchInTime: existingIn, punchOutTime: null });

    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-21',
      requested_in_time: taipei('2026-01-21T08:00:00'),
    });

    const res = await reject(managerToken, req.id, '證據不足');
    expect(res.status).toBe(200);

    const check = await testPool.query(
      `SELECT punch_in_time, punch_out_time FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-21'`
    );
    expect(new Date(check.rows[0].punch_in_time).toISOString()).toBe(new Date(existingIn).toISOString());
    expect(check.rows[0].punch_out_time).toBeNull();
  });

  it('原狀態 late，補入寬限期內時間並核准 → status 變 normal', async () => {
    await insertAttendance({
      punchDate: '2026-01-22',
      punchInTime: taipei('2026-01-22T09:25:00'),
      punchOutTime: null,
      status: 'late',
    });

    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-22',
      requested_in_time: taipei('2026-01-22T09:05:00'),
    });
    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT status FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-22'`
    );
    expect(check.rows[0].status).toBe('normal');
  });

  it('原狀態 normal，補入超過寬限期時間並核准 → status 變 late', async () => {
    await insertAttendance({
      punchDate: '2026-01-23',
      punchInTime: taipei('2026-01-23T09:05:00'),
      punchOutTime: null,
      status: 'normal',
    });

    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-23',
      requested_in_time: taipei('2026-01-23T09:25:00'),
    });
    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT status FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-23'`
    );
    expect(check.rows[0].status).toBe('late');
  });

  it('補打卡指定的時間與正常打卡相同時間 → 兩者 status 完全相同（共用判定函式）', async () => {
    // 兩個日期都須為工作日：非工作日一律判定 holiday_work，不會走到 judgeStatus，
    // 就沒有「共用判定函式」可驗證了（見 2026-02-02、2026-02-03 皆為平日）。
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-02-02T01:05:00.000Z')); // Taipei 2026-02-02 09:05:00

    const normalPunchRes = await request(app)
      .post('/api/attendance/punch-in')
      .set('Authorization', `Bearer ${employeeToken}`);
    const normalStatus = normalPunchRes.body.attendance.status;

    vi.useRealTimers();

    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-02-03',
      requested_in_time: taipei('2026-02-03T09:05:00'),
    });
    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT status FROM attendances WHERE user_id = 3 AND punch_date = '2026-02-03'`
    );
    expect(check.rows[0].status).toBe(normalStatus);
  });

  it('核准後同時具備上下班時間 → work_hours 重新計算正確', async () => {
    const req = await createPunchRequest(employeeToken, {
      type: 'both',
      target_date: '2026-01-26',
      requested_in_time: taipei('2026-01-26T09:00:00'),
      requested_out_time: taipei('2026-01-26T18:00:00'),
    });
    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT work_hours FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-26'`
    );
    // 09:00–18:00 扣 1 小時午休 = 8 小時，18:00 剛好等於正常工時結束時間（未超過不封頂）。
    expect(Number(check.rows[0].work_hours)).toBe(8);
  });

  it('核准後僅有單邊時間 → work_hours 為 NULL', async () => {
    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-27',
      requested_in_time: taipei('2026-01-27T09:00:00'),
    });
    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT work_hours FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-27'`
    );
    expect(check.rows[0].work_hours).toBeNull();
  });

  it('核准後出勤紀錄的 punch_date 等於申請單的 target_date（不因時區位移）', async () => {
    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-28',
      requested_in_time: taipei('2026-01-28T09:00:00'),
    });
    await approve(managerToken, req.id);

    const check = await testPool.query(
      `SELECT to_char(punch_date, 'YYYY-MM-DD') AS punch_date FROM attendances WHERE user_id = 3 AND punch_date = '2026-01-28'`
    );
    expect(check.rows[0].punch_date).toBe('2026-01-28');
  });

  it('交易回滾測試：出勤寫入失敗 → 申請單 status 仍為 pending', async () => {
    const req = await createPunchRequest(employeeToken, {
      type: 'in',
      target_date: '2026-01-29',
      requested_in_time: taipei('2026-01-29T09:00:00'),
    });

    const spy = vi
      .spyOn(attendanceRepository, 'upsertAttendance')
      .mockRejectedValueOnce(new Error('模擬出勤寫入失敗'));

    const res = await approve(managerToken, req.id);
    expect(res.status).toBe(500);
    spy.mockRestore();

    const check = await testPool.query(`SELECT status FROM punch_requests WHERE id = $1`, [req.id]);
    expect(check.rows[0].status).toBe('pending');
  });
});
