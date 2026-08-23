import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('GET /api/settings', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('已登入者讀取 → 200 且為單一物件', async () => {
    const token = await loginAndGetToken('employee@demo.com', 'Employee123!');
    const res = await request(app).get('/api/settings').set('Authorization', `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(Array.isArray(res.body.settings)).toBe(false);
    expect(res.body.settings).toMatchObject({
      work_start_time: '09:00:00',
      work_end_time: '18:00:00',
      grace_period_minutes: 10,
    });
  });

  it('未登入 → 401', async () => {
    const res = await request(app).get('/api/settings');
    expect(res.status).toBe(401);
  });
});

describe('PUT /api/settings', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  const validPayload = { work_start_time: '08:30', work_end_time: '17:30', grace_period_minutes: 15 };

  it('admin 修改成功 → 200', async () => {
    const token = await loginAndGetToken('admin@demo.com', 'Admin123!');
    const res = await request(app).put('/api/settings').set('Authorization', `Bearer ${token}`).send(validPayload);

    expect(res.status).toBe(200);
    expect(res.body.settings.grace_period_minutes).toBe(15);
  });

  it('manager 與 employee 修改 → 403 且設定未變更', async () => {
    const before = await testPool.query('SELECT * FROM system_settings WHERE id = 1');

    const managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
    const employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');

    const managerRes = await request(app)
      .put('/api/settings')
      .set('Authorization', `Bearer ${managerToken}`)
      .send(validPayload);
    const employeeRes = await request(app)
      .put('/api/settings')
      .set('Authorization', `Bearer ${employeeToken}`)
      .send(validPayload);

    expect(managerRes.status).toBe(403);
    expect(employeeRes.status).toBe(403);

    const after = await testPool.query('SELECT * FROM system_settings WHERE id = 1');
    expect(after.rows[0]).toEqual(before.rows[0]);
  });

  it('下班時間早於或等於上班時間 → 400', async () => {
    const token = await loginAndGetToken('admin@demo.com', 'Admin123!');

    const earlier = await request(app)
      .put('/api/settings')
      .set('Authorization', `Bearer ${token}`)
      .send({ work_start_time: '18:00', work_end_time: '09:00', grace_period_minutes: 10 });
    expect(earlier.status).toBe(400);

    const equal = await request(app)
      .put('/api/settings')
      .set('Authorization', `Bearer ${token}`)
      .send({ work_start_time: '09:00', work_end_time: '09:00', grace_period_minutes: 10 });
    expect(equal.status).toBe(400);
  });

  it('grace_period_minutes 為 -1 或 241 → 400', async () => {
    const token = await loginAndGetToken('admin@demo.com', 'Admin123!');

    const negative = await request(app)
      .put('/api/settings')
      .set('Authorization', `Bearer ${token}`)
      .send({ work_start_time: '09:00', work_end_time: '18:00', grace_period_minutes: -1 });
    expect(negative.status).toBe(400);

    const tooLarge = await request(app)
      .put('/api/settings')
      .set('Authorization', `Bearer ${token}`)
      .send({ work_start_time: '09:00', work_end_time: '18:00', grace_period_minutes: 241 });
    expect(tooLarge.status).toBe(400);
  });

  it('時間格式非 HH:mm → 400', async () => {
    const token = await loginAndGetToken('admin@demo.com', 'Admin123!');
    const res = await request(app)
      .put('/api/settings')
      .set('Authorization', `Bearer ${token}`)
      .send({ work_start_time: '9:00', work_end_time: '18:00', grace_period_minutes: 10 });
    expect(res.status).toBe(400);
  });

  it('system_settings 列數恆為 1（嘗試插入第二列應被 CHECK 約束拒絕）', async () => {
    await expect(
      testPool.query(
        `INSERT INTO system_settings (id, work_start_time, work_end_time, grace_period_minutes) VALUES (2, '09:00', '18:00', 10)`
      )
    ).rejects.toBeDefined();

    const count = await testPool.query('SELECT COUNT(*) FROM system_settings');
    expect(Number(count.rows[0].count)).toBe(1);
  });
});
