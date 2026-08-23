import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('GET /api/rooms', () => {
  let employeeToken;

  beforeEach(async () => {
    await setupTestDb();
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
  });

  it('回四個場地且欄位完整', async () => {
    const res = await request(app).get('/api/rooms').set('Authorization', `Bearer ${employeeToken}`);

    expect(res.status).toBe(200);
    expect(res.body.rooms).toHaveLength(4);
    for (const room of res.body.rooms) {
      expect(room).toHaveProperty('id');
      expect(room).toHaveProperty('name');
      expect(room).toHaveProperty('capacity');
      expect(room).toHaveProperty('location_info');
    }
  });

  it('未登入 → 401', async () => {
    const res = await request(app).get('/api/rooms');
    expect(res.status).toBe(401);
  });

  it('多次呼叫順序一致', async () => {
    const res1 = await request(app).get('/api/rooms').set('Authorization', `Bearer ${employeeToken}`);
    const res2 = await request(app).get('/api/rooms').set('Authorization', `Bearer ${employeeToken}`);

    expect(res1.body.rooms.map((r) => r.id)).toEqual(res2.body.rooms.map((r) => r.id));
    expect(res1.body.rooms.map((r) => r.id)).toEqual([1, 2, 3, 4]);
  });
});
