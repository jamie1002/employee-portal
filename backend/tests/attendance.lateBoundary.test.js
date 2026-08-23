import { describe, it, expect, beforeEach, vi } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { judgeStatus } from '../src/services/attendance.service.js';
import { setupTestDb } from './helpers/db.js';

const TIMEZONE = 'Asia/Taipei';
const DEFAULT_SETTINGS = { work_start_time: '09:00:00', grace_period_minutes: 10 };

// 建立台北時間某日 hms 對應的 Date（Asia/Taipei 為 UTC+8，無日光節約）。
function taipeiTime(hms) {
  return new Date(`2026-03-04T${hms}+08:00`);
}

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('judgeStatus：遲到判定邊界（純函式）', () => {
  it('08:30:00 → normal（提早打卡）', () => {
    expect(judgeStatus(taipeiTime('08:30:00'), DEFAULT_SETTINGS, TIMEZONE)).toBe('normal');
  });

  it('09:05:00 → normal（寬限期內）', () => {
    expect(judgeStatus(taipeiTime('09:05:00'), DEFAULT_SETTINGS, TIMEZONE)).toBe('normal');
  });

  it('09:10:00 → normal（恰好等於截止時刻）', () => {
    expect(judgeStatus(taipeiTime('09:10:00'), DEFAULT_SETTINGS, TIMEZONE)).toBe('normal');
  });

  it('09:10:01 → late（超過截止時刻一秒）', () => {
    expect(judgeStatus(taipeiTime('09:10:01'), DEFAULT_SETTINGS, TIMEZONE)).toBe('late');
  });

  it('寬限為 0 分鐘時，09:00:00 → normal、09:00:01 → late', () => {
    const noGraceSettings = { work_start_time: '09:00:00', grace_period_minutes: 0 };
    expect(judgeStatus(taipeiTime('09:00:00'), noGraceSettings, TIMEZONE)).toBe('normal');
    expect(judgeStatus(taipeiTime('09:00:01'), noGraceSettings, TIMEZONE)).toBe('late');
  });
});

describe('遲到判定：設定變更即時生效', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('管理者將寬限由 10 改為 0 後打卡 → 判定使用新設定（不使用快取）', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(taipeiTime('09:05:00'));

    try {
      const employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
      const firstPunch = await request(app)
        .post('/api/attendance/punch-in')
        .set('Authorization', `Bearer ${employeeToken}`);
      expect(firstPunch.body.attendance.status).toBe('normal');

      const adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
      await request(app)
        .put('/api/settings')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ work_start_time: '09:00', work_end_time: '18:00', grace_period_minutes: 0 });

      const managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
      const secondPunch = await request(app)
        .post('/api/attendance/punch-in')
        .set('Authorization', `Bearer ${managerToken}`);
      expect(secondPunch.body.attendance.status).toBe('late');
    } finally {
      vi.useRealTimers();
    }
  });
});
