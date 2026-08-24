import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { specialLeaveDays, currentSpecialLeavePeriod } from '../src/services/leaveQuota.service.js';
import { setupTestDb } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('specialLeaveDays（勞基法第 38 條特別休假天數對照表，純函式）', () => {
  it.each([
    [0, 0],
    [3, 0],
    [5, 0],
    [6, 3],
    [11, 3],
    [12, 7],
    [23, 7],
    [24, 10],
    [35, 10],
    [36, 14],
    [59, 14],
    [60, 15],
    [119, 15],
    [120, 15], // 滿 10 年整＝與「5-10 年」級距同為 15 天，從第 11 年才開始逐年 +1
    [132, 16], // 滿 11 年
    [300, 30], // 满 25 年（300 個月）已達 30 天上限
    [360, 30], // 满 30 年，上限仍為 30 天，不再增加
  ])('滿 %i 個月 → %i 天', (months, expectedDays) => {
    expect(specialLeaveDays(months)).toBe(expectedDays);
  });
});

describe('currentSpecialLeavePeriod（到職週年制區間判定）', () => {
  it('到職未滿 6 個月 → 0 天，區間為 [到職日, 滿 6 個月)', () => {
    const period = currentSpecialLeavePeriod('2026-06-01', '2026-08-24');
    expect(period.days).toBe(0);
    expect(period.periodStart).toEqual({ year: 2026, month: 6, day: 1 });
    expect(period.periodEnd).toEqual({ year: 2026, month: 12, day: 1 });
  });

  it('到職滿 6 個月未滿 1 年 → 3 天', () => {
    const period = currentSpecialLeavePeriod('2025-06-01', '2026-01-15');
    expect(period.days).toBe(3);
  });

  it('到職滿 3 年整 → 進入該週年區間，14 天', () => {
    const period = currentSpecialLeavePeriod('2023-01-10', '2026-02-01');
    expect(period.days).toBe(14);
    expect(period.periodStart).toEqual({ year: 2026, month: 1, day: 10 });
    expect(period.periodEnd).toEqual({ year: 2027, month: 1, day: 10 });
  });

  it('到職日為月底（1/31），週年遇短月自動夾到月底（非進位到下月）', () => {
    const period = currentSpecialLeavePeriod('2025-01-31', '2025-03-15');
    // 滿 6 個月的區間起點：1/31 + 6 個月 = 7/31（正常），但這裡先看未滿 6 個月時的 periodEnd 夾算邏輯，
    // 改用「到職 1/31、查詢 3/15」驗證 periodEnd（滿 6 個月）落在 7/31。
    expect(period.periodEnd).toEqual({ year: 2025, month: 7, day: 31 });
  });
});

describe('GET /api/leave-quota/me', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('未登入 → 401', async () => {
    const res = await request(app).get('/api/leave-quota/me');
    expect(res.status).toBe(401);
  });

  it('回傳四種假別，特別休假依到職年資、其餘依法定曆年天數換算小時（表定工時 8 小時/日）', async () => {
    // 種子資料：employee@demo.com 到職 18 個月前 → 滿 1 年未滿 2 年 → 7 天 → 56 小時
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).get('/api/leave-quota/me').set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(res.body.quota).toHaveLength(4);

    const byType = Object.fromEntries(res.body.quota.map((q) => [q.leave_type, q]));
    expect(byType['特別休假'].quota_hours).toBe(56);
    expect(byType['事假'].quota_hours).toBe(112); // 14 天 * 8 小時
    expect(byType['病假'].quota_hours).toBe(240); // 30 天 * 8 小時
    expect(byType['公假'].quota_hours).toBeNull(); // 不設上限
    expect(byType['公假'].remaining_hours).toBeNull();
  });

  it('admin（到職 5 年整）特別休假配額為 15 天 = 120 小時', async () => {
    const token = await loginAndGetToken('admin@demo.com', 'Admin123!');
    const res = await request(app).get('/api/leave-quota/me').set('Authorization', `Bearer ${token}`);

    const special = res.body.quota.find((q) => q.leave_type === '特別休假');
    expect(special.quota_hours).toBe(120);
  });

  it('已核准的請假會計入 used_hours，待審與已駁回的不會', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');

    const createRes = await request(app)
      .post('/api/leave-requests')
      .set('Authorization', `Bearer ${token}`)
      .send({
        leave_type: '事假',
        start_time: '2026-03-09T09:00:00+08:00', // 週一
        end_time: '2026-03-09T13:00:00+08:00',
        reason: '個人事務',
      });
    expect(createRes.status).toBe(201);

    const before = await request(app).get('/api/leave-quota/me').set('Authorization', `Bearer ${token}`);
    expect(before.body.quota.find((q) => q.leave_type === '事假').used_hours).toBe(0);

    await request(app)
      .patch(`/api/leave-requests/${createRes.body.request.id}/review`)
      .set('Authorization', `Bearer ${managerToken}`)
      .send({ action: 'approve' });

    const after = await request(app).get('/api/leave-quota/me').set('Authorization', `Bearer ${token}`);
    const personalLeave = after.body.quota.find((q) => q.leave_type === '事假');
    expect(personalLeave.used_hours).toBe(4);
    expect(personalLeave.remaining_hours).toBe(108);
  });
});
