import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';
import * as demoSeed from '../src/services/demoSeed.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('展示資料重置（SPEC §7.3）', () => {
  let adminToken;
  let managerToken;
  let employeeToken;

  beforeEach(async () => {
    await setupTestDb();
    adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('admin 重置 → 200 且回傳各表筆數摘要', async () => {
    const res = await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);

    expect(res.status).toBe(200);
    expect(res.body.counts.rooms).toBe(4);
    expect(res.body.counts.system_settings).toBe(1);
  });

  it('manager 與 employee 重置 → 403 且資料未變更；未登入 → 401', async () => {
    const managerRes = await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${managerToken}`);
    expect(managerRes.status).toBe(403);

    const employeeRes = await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${employeeToken}`);
    expect(employeeRes.status).toBe(403);

    const anonymousRes = await request(app).post('/api/demo/reset');
    expect(anonymousRes.status).toBe(401);

    const check = await testPool.query('SELECT COUNT(*) FROM users');
    expect(Number(check.rows[0].count)).toBe(8);
  });

  it('重置前建立額外申請單與預約 → 重置後這些資料消失', async () => {
    await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({
        room_id: 3,
        title: '訪客亂訂的會議',
        start_time: '2099-01-01T09:00:00+08:00',
        end_time: '2099-01-01T10:00:00+08:00',
      });

    await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);

    const check = await testPool.query("SELECT COUNT(*) FROM room_bookings WHERE title = '訪客亂訂的會議'");
    expect(Number(check.rows[0].count)).toBe(0);
  });

  it('展示帳號密碼固定不可變更（403），重置後 is_first_login 皆為 false 且可用預設密碼登入', async () => {
    // 三組展示帳號的帳密須與 README 公告的值一致，不論重置與否都不能被改掉
    // （見 auth.service.js 的 DEMO_ACCOUNT_EMAILS 鎖定）。
    const blockedRes = await request(app)
      .post('/api/auth/change-password')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ oldPassword: 'Employee123!', newPassword: 'Changed123!' });
    expect(blockedRes.status).toBe(403);

    await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);

    const check = await testPool.query(
      "SELECT email, is_first_login FROM users WHERE email IN ('admin@demo.com', 'manager@demo.com', 'employee@demo.com')"
    );
    expect(check.rows.every((row) => row.is_first_login === false)).toBe(true);

    const loginRes = await request(app)
      .post('/api/auth/login')
      .send({ email: 'employee@demo.com', password: 'Employee123!' });
    expect(loginRes.status).toBe(200);
    expect(loginRes.body.user.is_first_login).toBe(false);
  });

  it('各表筆數符合種子定義', async () => {
    const res = await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);

    expect(res.body.counts).toMatchObject({
      rooms: 4,
      system_settings: 1,
      departments: 2,
      users: 8,
      holidays: 15,
    });
  });

  it('重置後建立新資料，其 id 自種子資料筆數之後接續起算（RESTART IDENTITY 生效）', async () => {
    await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);

    // 種子資料已預先寫入 2 筆 room_bookings，RESTART IDENTITY 後序號從 1 起算，
    // 故種子的下一筆（本次新建立的）id 應為 3，而非延續重置前的舊序號。
    const freshAdminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
    const res = await request(app)
      .post('/api/room-bookings')
      .set('Authorization', `Bearer ${freshAdminToken}`)
      .send({
        room_id: 4,
        title: '重置後新增的預約',
        start_time: '2099-02-01T09:00:00+08:00',
        end_time: '2099-02-01T10:00:00+08:00',
      });

    expect(res.body.booking.id).toBe(3);
  });

  it('連續重置兩次皆成功且結果相同', async () => {
    const first = await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);
    const second = await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);

    expect(first.status).toBe(200);
    expect(second.status).toBe(200);
    expect(second.body.counts).toEqual(first.body.counts);
  });

  it('以 mock 使 seed 步驟失敗 → 全部回滾，資料維持重置前狀態', async () => {
    vi.spyOn(demoSeed, 'runSeed').mockRejectedValueOnce(new Error('模擬種子資料寫入失敗'));

    const beforeCount = await testPool.query('SELECT COUNT(*) FROM users');

    const res = await request(app).post('/api/demo/reset').set('Authorization', `Bearer ${adminToken}`);
    expect(res.status).toBe(500);

    const afterCount = await testPool.query('SELECT COUNT(*) FROM users');
    expect(Number(afterCount.rows[0].count)).toBe(Number(beforeCount.rows[0].count));

    const stillLoginRes = await request(app)
      .post('/api/auth/login')
      .send({ email: 'admin@demo.com', password: 'Admin123!' });
    expect(stillLoginRes.status).toBe(200);
  });
});
