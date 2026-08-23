import { describe, it, expect, beforeEach } from 'vitest';
import express from 'express';
import request from 'supertest';
import { authenticate } from '../src/middleware/authenticate.js';
import { authorize, assertSameDepartment, assertNotSelfReview } from '../src/middleware/authorize.js';
import { errorHandler } from '../src/middleware/errorHandler.js';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

// 測試專用 app：不掛真正的業務路由，只組合待測的授權 middleware，
// 驗證 authenticate / authorize / assertSameDepartment / assertNotSelfReview 的正交行為。
const testApp = express();
testApp.use(express.json());

testApp.get('/test/admin-only', authenticate, authorize('admin'), (req, res) => {
  res.status(200).json({ ok: true });
});

testApp.get('/test/admin-or-manager', authenticate, authorize('admin', 'manager'), (req, res) => {
  res.status(200).json({ ok: true });
});

testApp.get(
  '/test/same-department/:targetUserId',
  authenticate,
  authorize('admin', 'manager'),
  assertSameDepartment((req) => Number(req.params.targetUserId)),
  (req, res) => {
    res.status(200).json({ ok: true });
  }
);

testApp.post(
  '/test/review/:ownerId',
  authenticate,
  assertNotSelfReview((req) => Number(req.params.ownerId)),
  (req, res) => {
    res.status(200).json({ ok: true });
  }
);

testApp.use(errorHandler);

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('授權中介層', () => {
  let adminToken;
  let managerToken;
  let employeeToken;
  let crossDeptEmployeeId;
  let noDeptEmployeeId;

  beforeEach(async () => {
    await setupTestDb();

    adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');

    const crossDept = await testPool.query(
      `INSERT INTO users (name, email, password_hash, role, department_id)
       VALUES ('跨部門員工', 'cross-dept@test.local', 'x', 'employee', 2) RETURNING id`
    );
    crossDeptEmployeeId = crossDept.rows[0].id;

    const noDept = await testPool.query(
      `INSERT INTO users (name, email, password_hash, role, department_id)
       VALUES ('無部門員工', 'no-dept@test.local', 'x', 'employee', NULL) RETURNING id`
    );
    noDeptEmployeeId = noDept.rows[0].id;
  });

  it("authorize('admin') 對 employee 回 403、對 admin 放行", async () => {
    const forbidden = await request(testApp).get('/test/admin-only').set('Authorization', `Bearer ${employeeToken}`);
    expect(forbidden.status).toBe(403);

    const allowed = await request(testApp).get('/test/admin-only').set('Authorization', `Bearer ${adminToken}`);
    expect(allowed.status).toBe(200);
  });

  it("authorize('admin', 'manager') 對 manager 放行", async () => {
    const res = await request(testApp)
      .get('/test/admin-or-manager')
      .set('Authorization', `Bearer ${managerToken}`);
    expect(res.status).toBe(200);
  });

  it('未帶 token 存取同時套用 authenticate 與 authorize 的路由 → 401 而非 403', async () => {
    const res = await request(testApp).get('/test/admin-only');
    expect(res.status).toBe(401);
  });

  it('assertSameDepartment：manager 對同部門成員放行、對跨部門成員回 403、對 department_id 為 NULL 的成員回 403、admin 一律放行', async () => {
    const sameDept = await request(testApp)
      .get('/test/same-department/3')
      .set('Authorization', `Bearer ${managerToken}`);
    expect(sameDept.status).toBe(200);

    const crossDept = await request(testApp)
      .get(`/test/same-department/${crossDeptEmployeeId}`)
      .set('Authorization', `Bearer ${managerToken}`);
    expect(crossDept.status).toBe(403);

    const noDept = await request(testApp)
      .get(`/test/same-department/${noDeptEmployeeId}`)
      .set('Authorization', `Bearer ${managerToken}`);
    expect(noDept.status).toBe(403);

    const adminOnCrossDept = await request(testApp)
      .get(`/test/same-department/${crossDeptEmployeeId}`)
      .set('Authorization', `Bearer ${adminToken}`);
    expect(adminOnCrossDept.status).toBe(200);
  });

  it('assertNotSelfReview：對自己的資源回 403，admin 對自己的資源同樣回 403', async () => {
    const managerSelf = await request(testApp)
      .post('/test/review/2')
      .set('Authorization', `Bearer ${managerToken}`);
    expect(managerSelf.status).toBe(403);

    const adminSelf = await request(testApp)
      .post('/test/review/1')
      .set('Authorization', `Bearer ${adminToken}`);
    expect(adminSelf.status).toBe(403);

    const managerOnOther = await request(testApp)
      .post('/test/review/3')
      .set('Authorization', `Bearer ${managerToken}`);
    expect(managerOnOther.status).toBe(200);
  });
});
