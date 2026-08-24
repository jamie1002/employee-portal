import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

describe('員工與部門管理', () => {
  let adminToken;
  let managerToken;
  let employeeToken;

  beforeEach(async () => {
    await setupTestDb();
    adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
  });

  describe('POST /api/users', () => {
    it('admin 建立帳號 → 201，is_first_login 為 true，回應不含 password_hash', async () => {
      const res = await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '新員工', email: 'newstaff1@demo.com', role: 'employee', department_id: 1, password: 'Staff1234!' });

      expect(res.status).toBe(201);
      expect(res.body.user.is_first_login).toBe(true);
      expect(res.body.user.password_hash).toBeUndefined();
    });

    it('新帳號以初始密碼登入成功且 is_first_login 為 true', async () => {
      await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '新員工', email: 'newstaff2@demo.com', role: 'employee', department_id: 1, password: 'Staff1234!' });

      const loginRes = await request(app)
        .post('/api/auth/login')
        .send({ email: 'newstaff2@demo.com', password: 'Staff1234!' });

      expect(loginRes.status).toBe(200);
      expect(loginRes.body.user.is_first_login).toBe(true);
    });

    it('電子郵件重複 → 409', async () => {
      const res = await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '重複', email: 'employee@demo.com', role: 'employee', department_id: 1, password: 'Staff1234!' });

      expect(res.status).toBe(409);
    });

    it('角色不合法 → 400', async () => {
      const res = await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '角色錯誤', email: 'newstaff3@demo.com', role: 'superadmin', department_id: 1, password: 'Staff1234!' });

      expect(res.status).toBe(400);
    });

    it('部門不存在 → 400', async () => {
      const res = await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '部門錯誤', email: 'newstaff4@demo.com', role: 'employee', department_id: 999, password: 'Staff1234!' });

      expect(res.status).toBe(400);
    });

    it('唯一管理者：系統已有 admin 時，建立新的 admin 帳號 → 400', async () => {
      const res = await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '第二管理者', email: 'second-admin@demo.com', role: 'admin', department_id: null, password: 'Staff1234!' });

      expect(res.status).toBe(400);
      expect(res.body.error.code).toBe('SINGLE_ADMIN_ONLY');
    });

    it('manager 與 employee 建立帳號 → 403', async () => {
      const managerRes = await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${managerToken}`)
        .send({ name: 'x', email: 'staff5@demo.com', role: 'employee', department_id: 1, password: 'Staff1234!' });
      expect(managerRes.status).toBe(403);

      const employeeRes = await request(app)
        .post('/api/users')
        .set('Authorization', `Bearer ${employeeToken}`)
        .send({ name: 'x', email: 'staff6@demo.com', role: 'employee', department_id: 1, password: 'Staff1234!' });
      expect(employeeRes.status).toBe(403);
    });
  });

  describe('PUT /api/users/:id', () => {
    it('admin 修改成功 → 200', async () => {
      const res = await request(app)
        .put('/api/users/3')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '改名員工', email: 'employee@demo.com', role: 'employee', department_id: 1 });

      expect(res.status).toBe(200);
      expect(res.body.user.name).toBe('改名員工');
    });

    it('修改為已存在的電子郵件 → 409', async () => {
      const res = await request(app)
        .put('/api/users/3')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '一般員工', email: 'manager@demo.com', role: 'employee', department_id: 1 });

      expect(res.status).toBe(409);
    });

    it('系統僅剩一位 admin 時，把自己的角色改掉 → 400，角色未變更（避免零管理者死局）', async () => {
      const res = await request(app)
        .put('/api/users/1')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '系統管理者', email: 'admin@demo.com', role: 'employee', department_id: null });

      expect(res.status).toBe(400);
      expect(res.body.error.code).toBe('LAST_ADMIN_PROTECTED');

      const check = await testPool.query('SELECT role FROM users WHERE id = 1');
      expect(check.rows[0].role).toBe('admin');
    });

    it('唯一管理者：系統已有 admin 時，把其他人改成 admin → 400，角色未變更', async () => {
      const res = await request(app)
        .put('/api/users/2')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '部門主管', email: 'manager@demo.com', role: 'admin', department_id: 1 });

      expect(res.status).toBe(400);
      expect(res.body.error.code).toBe('SINGLE_ADMIN_ONLY');

      const check = await testPool.query('SELECT role FROM users WHERE id = 2');
      expect(check.rows[0].role).toBe('manager');
    });

    it('編輯表單可補上分機號碼與到職日', async () => {
      const res = await request(app)
        .put('/api/users/3')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({
          name: '一般員工',
          email: 'employee@demo.com',
          role: 'employee',
          department_id: 1,
          extension_number: '2099',
          hire_date: '2020-05-01',
        });

      expect(res.status).toBe(200);
      expect(res.body.user.extension_number).toBe('2099');
      expect(res.body.user.hire_date).toBe('2020-05-01');
    });
  });

  describe('DELETE /api/users/:id', () => {
    it('admin 刪除帳號 → 200/204 且無法再登入', async () => {
      const res = await request(app).delete('/api/users/3').set('Authorization', `Bearer ${adminToken}`);
      expect([200, 204]).toContain(res.status);

      const loginRes = await request(app)
        .post('/api/auth/login')
        .send({ email: 'employee@demo.com', password: 'Employee123!' });
      expect(loginRes.status).toBe(401);
    });

    it('admin 刪除自己的帳號 → 400', async () => {
      const res = await request(app).delete('/api/users/1').set('Authorization', `Bearer ${adminToken}`);
      expect(res.status).toBe(400);
    });

    it('刪除不存在的帳號 → 404', async () => {
      const res = await request(app).delete('/api/users/999999').set('Authorization', `Bearer ${adminToken}`);
      expect(res.status).toBe(404);
    });
  });

  describe('GET /api/users', () => {
    it('admin 查詢 → 全公司且不含 password_hash', async () => {
      const res = await request(app).get('/api/users').set('Authorization', `Bearer ${adminToken}`);

      expect(res.status).toBe(200);
      expect(res.body.users.length).toBeGreaterThanOrEqual(3);
      expect(res.body.users.every((u) => u.password_hash === undefined)).toBe(true);
    });

    it('manager 查詢 → 全公司（員工資訊是通訊錄用途，不再限縮部門）', async () => {
      const res = await request(app).get('/api/users').set('Authorization', `Bearer ${managerToken}`);

      expect(res.status).toBe(200);
      expect(res.body.users.length).toBeGreaterThanOrEqual(8);
      expect(res.body.users.some((u) => u.department_id === 2)).toBe(true);
    });

    it('manager 帶 department_id 查詢 → 可篩選任一部門', async () => {
      const res = await request(app)
        .get('/api/users')
        .query({ department_id: 2 })
        .set('Authorization', `Bearer ${managerToken}`);

      expect(res.status).toBe(200);
      expect(res.body.users.every((u) => u.department_id === 2)).toBe(true);
    });

    it('employee 查詢 → 200，全公司皆可查（通訊錄用途）', async () => {
      const res = await request(app).get('/api/users').set('Authorization', `Bearer ${employeeToken}`);
      expect(res.status).toBe(200);
      expect(res.body.users.length).toBeGreaterThanOrEqual(8);
    });
  });

  describe('部門管理', () => {
    it('部門清單含主管姓名與成員人數', async () => {
      const res = await request(app).get('/api/departments').set('Authorization', `Bearer ${adminToken}`);

      expect(res.status).toBe(200);
      const infoDept = res.body.departments.find((d) => d.id === 1);
      expect(infoDept.manager_name).toBe('部門主管');
      expect(infoDept.member_count).toBeGreaterThanOrEqual(2);
    });

    it('指定 employee 為部門主管 → 400', async () => {
      const res = await request(app)
        .post('/api/departments')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '新部門', manager_id: 3 });

      expect(res.status).toBe(400);
    });

    it('admin 建立部門成功 → 201', async () => {
      const res = await request(app)
        .post('/api/departments')
        .set('Authorization', `Bearer ${adminToken}`)
        .send({ name: '新部門', manager_id: 2 });

      expect(res.status).toBe(201);
      expect(res.body.department.name).toBe('新部門');
    });

    it('刪除仍有成員的部門 → 200，成員保留且 department_id 為 NULL', async () => {
      const res = await request(app).delete('/api/departments/1').set('Authorization', `Bearer ${adminToken}`);
      expect(res.status).toBe(200);

      const check = await testPool.query('SELECT department_id FROM users WHERE id = 3');
      expect(check.rows[0].department_id).toBeNull();
    });

    it('非 admin 維護部門 → 403', async () => {
      const res = await request(app)
        .post('/api/departments')
        .set('Authorization', `Bearer ${managerToken}`)
        .send({ name: '不允許', manager_id: null });

      expect(res.status).toBe(403);
    });
  });
});
