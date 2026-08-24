import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { calculateLeaveHours, calculateOvertimeHours } from '../src/services/leaveHours.service.js';
import { setupTestDb } from './helpers/db.js';

const SETTINGS = { work_start_time: '09:00', work_end_time: '18:00' };
const TZ = 'Asia/Taipei';

// 2026-03-06 為週五、2026-03-07/08 為週六日、2026-03-09 為週一。
function taipei(dateTime) {
  return `${dateTime}+08:00`;
}

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('calculateLeaveHours（純函式，表格驅動）', () => {
  it('單一工作日 09:00–18:00（表定同）→ 9', () => {
    const hours = calculateLeaveHours(taipei('2026-03-06T09:00:00'), taipei('2026-03-06T18:00:00'), SETTINGS, TZ);
    expect(hours).toBe(9);
  });

  it('單一工作日 13:00–17:00 → 4', () => {
    const hours = calculateLeaveHours(taipei('2026-03-06T13:00:00'), taipei('2026-03-06T17:00:00'), SETTINGS, TZ);
    expect(hours).toBe(4);
  });

  it('週五 09:00 至下週一 18:00 → 18（排除週六日）', () => {
    const hours = calculateLeaveHours(taipei('2026-03-06T09:00:00'), taipei('2026-03-09T18:00:00'), SETTINGS, TZ);
    expect(hours).toBe(18);
  });

  it('工作日 07:00–20:00（表定 09:00–18:00）→ 9（僅計交集）', () => {
    const hours = calculateLeaveHours(taipei('2026-03-06T07:00:00'), taipei('2026-03-06T20:00:00'), SETTINGS, TZ);
    expect(hours).toBe(9);
  });

  it('週六 09:00 至週日 18:00 → 0', () => {
    const hours = calculateLeaveHours(taipei('2026-03-07T09:00:00'), taipei('2026-03-08T18:00:00'), SETTINGS, TZ);
    expect(hours).toBe(0);
  });

  it('加班：週六 09:00–13:00 → hours 為 4（不扣週末）', () => {
    const hours = calculateOvertimeHours(taipei('2026-03-07T09:00:00'), taipei('2026-03-07T13:00:00'));
    expect(hours).toBe(4);
  });

  it('holidayDates 內的國定假日一併排除：2026-05-01（週五，勞動節）09:00–18:00 → 0', () => {
    const holidayDates = new Set(['2026-05-01']);
    const hours = calculateLeaveHours(
      taipei('2026-05-01T09:00:00'),
      taipei('2026-05-01T18:00:00'),
      SETTINGS,
      TZ,
      holidayDates
    );
    expect(hours).toBe(0);
  });

  it('跨越國定假日的區間：週四 4/30 至週一 5/4，扣除週末與 5/1 勞動節 → 僅剩週四、週一共 18', () => {
    const holidayDates = new Set(['2026-05-01']);
    const hours = calculateLeaveHours(
      taipei('2026-04-30T09:00:00'),
      taipei('2026-05-04T18:00:00'),
      SETTINGS,
      TZ,
      holidayDates
    );
    expect(hours).toBe(18);
  });
});

describe('POST /api/leave-requests（時數計算與驗證）', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('週六至週日的請假申請 → 400', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/leave-requests')
      .set('Authorization', `Bearer ${token}`)
      .send({
        leave_type: '事假',
        start_time: taipei('2026-03-07T09:00:00'),
        end_time: taipei('2026-03-08T18:00:00'),
        reason: '個人事務',
      });

    expect(res.status).toBe(400);
  });

  it('end_time 早於或等於 start_time → 400', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/leave-requests')
      .set('Authorization', `Bearer ${token}`)
      .send({
        leave_type: '事假',
        start_time: taipei('2026-03-06T18:00:00'),
        end_time: taipei('2026-03-06T09:00:00'),
        reason: '個人事務',
      });

    expect(res.status).toBe(400);
  });

  it('不合法假別 → 400', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/leave-requests')
      .set('Authorization', `Bearer ${token}`)
      .send({
        leave_type: '不存在的假別',
        start_time: taipei('2026-03-06T09:00:00'),
        end_time: taipei('2026-03-06T18:00:00'),
        reason: '個人事務',
      });

    expect(res.status).toBe(400);
  });

  it('請假區間含種子資料的國定假日（2026-05-01 勞動節）→ hours 排除該天', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/leave-requests')
      .set('Authorization', `Bearer ${token}`)
      .send({
        leave_type: '事假',
        start_time: taipei('2026-05-01T09:00:00'),
        end_time: taipei('2026-05-01T18:00:00'),
        reason: '個人事務',
      });

    // 5/1 全天皆為國定假日，不含任何工作日，計算出的時數為 0，應被業務規則擋下回 400
    // （見 leaveRequest.service.js：hours <= 0 一律拒絕，不是靜默建立一筆 0 時數的請假單）。
    expect(res.status).toBe(400);
  });

  it('跨週末的請假申請建立成功，hours 與純函式計算結果一致', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app)
      .post('/api/leave-requests')
      .set('Authorization', `Bearer ${token}`)
      .send({
        leave_type: '特別休假',
        start_time: taipei('2026-03-06T09:00:00'),
        end_time: taipei('2026-03-09T18:00:00'),
        reason: '安排個人行程',
      });

    expect(res.status).toBe(201);
    expect(Number(res.body.request.hours)).toBe(18);
    expect(res.body.request.status).toBe('pending');
  });
});
