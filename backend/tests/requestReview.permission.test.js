import { describe, it, expect, beforeEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { setupTestDb, testPool } from './helpers/db.js';

async function loginAndGetToken(email, password) {
  const res = await request(app).post('/api/auth/login').send({ email, password });
  return res.body.token;
}

const REQUEST_TYPES = [
  {
    table: 'punch_requests',
    createPath: '/api/punch-requests',
    pendingPath: '/api/punch-requests/pending',
    reviewPath: (id) => `/api/punch-requests/${id}/review`,
    body: { type: 'in', target_date: '2026-01-15', requested_in_time: '2026-01-15T09:00:00+08:00', reason: '忘記打卡' },
    rawInsert: (userId) => [
      `INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, reason)
       VALUES ($1, '2026-01-15', 'in', '2026-01-15T09:00:00+08:00', '忘記打卡') RETURNING id`,
      [userId],
    ],
  },
  {
    table: 'leave_requests',
    createPath: '/api/leave-requests',
    pendingPath: '/api/leave-requests/pending',
    reviewPath: (id) => `/api/leave-requests/${id}/review`,
    body: {
      leave_type: '事假',
      start_time: '2026-01-15T09:00:00+08:00',
      end_time: '2026-01-15T18:00:00+08:00',
      reason: '個人事務',
    },
    rawInsert: (userId) => [
      `INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason)
       VALUES ($1, '事假', '2026-01-15T09:00:00+08:00', '2026-01-15T18:00:00+08:00', 9, '個人事務') RETURNING id`,
      [userId],
    ],
  },
  {
    table: 'overtime_requests',
    createPath: '/api/overtime-requests',
    pendingPath: '/api/overtime-requests/pending',
    reviewPath: (id) => `/api/overtime-requests/${id}/review`,
    body: { start_time: '2026-01-15T18:00:00+08:00', end_time: '2026-01-15T20:00:00+08:00', reason: '加班' },
    rawInsert: (userId) => [
      `INSERT INTO overtime_requests (user_id, start_time, end_time, hours, reason)
       VALUES ($1, '2026-01-15T18:00:00+08:00', '2026-01-15T20:00:00+08:00', 2, '加班') RETURNING id`,
      [userId],
    ],
  },
];

async function insertRawRequest(type, userId) {
  const [sql, params] = type.rawInsert(userId);
  const res = await testPool.query(sql, params);
  return res.rows[0].id;
}

describe('審核狀態機（三種申請單各驗證一次，確認共用 service 行為一致）', () => {
  let employeeToken;
  let managerToken;

  beforeEach(async () => {
    await setupTestDb();
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
  });

  for (const type of REQUEST_TYPES) {
    describe(type.table, () => {
      it('核准待審申請 → 200，status 為 approved，reviewer_id 與 reviewed_at 正確寫入', async () => {
        const createRes = await request(app)
          .post(type.createPath)
          .set('Authorization', `Bearer ${employeeToken}`)
          .send(type.body);
        const id = createRes.body.request.id;

        const res = await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'approve' });

        expect(res.status).toBe(200);
        expect(res.body.request.status).toBe('approved');
        expect(res.body.request.reviewer_id).toBe(2);
        expect(res.body.request.reviewed_at).toBeTruthy();
      });

      it('駁回並填備註 → 200，review_note 被保存', async () => {
        const createRes = await request(app)
          .post(type.createPath)
          .set('Authorization', `Bearer ${employeeToken}`)
          .send(type.body);
        const id = createRes.body.request.id;

        const res = await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'reject', review_note: '證明文件不足' });

        expect(res.status).toBe(200);
        expect(res.body.request.status).toBe('rejected');
        expect(res.body.request.review_note).toBe('證明文件不足');
      });

      it('駁回未填備註 → 400', async () => {
        const createRes = await request(app)
          .post(type.createPath)
          .set('Authorization', `Bearer ${employeeToken}`)
          .send(type.body);
        const id = createRes.body.request.id;

        const res = await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'reject' });

        expect(res.status).toBe(400);
      });

      it('對已核准的申請再次審核 → 409，原結果未被覆蓋', async () => {
        const createRes = await request(app)
          .post(type.createPath)
          .set('Authorization', `Bearer ${employeeToken}`)
          .send(type.body);
        const id = createRes.body.request.id;

        await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'approve' });

        const second = await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'reject', review_note: '想改成駁回' });

        expect(second.status).toBe(409);

        const check = await testPool.query(`SELECT status FROM ${type.table} WHERE id = $1`, [id]);
        expect(check.rows[0].status).toBe('approved');
      });

      it('對已駁回的申請再次審核 → 409', async () => {
        const createRes = await request(app)
          .post(type.createPath)
          .set('Authorization', `Bearer ${employeeToken}`)
          .send(type.body);
        const id = createRes.body.request.id;

        await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'reject', review_note: '不核准' });

        const second = await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'approve' });

        expect(second.status).toBe(409);
      });

      it('審核不存在的 id → 404', async () => {
        const res = await request(app)
          .patch(type.reviewPath(999999))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'approve' });

        expect(res.status).toBe(404);
      });

      it('action 非 approve/reject → 400', async () => {
        const createRes = await request(app)
          .post(type.createPath)
          .set('Authorization', `Bearer ${employeeToken}`)
          .send(type.body);
        const id = createRes.body.request.id;

        const res = await request(app)
          .patch(type.reviewPath(id))
          .set('Authorization', `Bearer ${managerToken}`)
          .send({ action: 'cancel' });

        expect(res.status).toBe(400);
      });
    });
  }
});

describe('審核權限範圍', () => {
  const type = REQUEST_TYPES[0];
  let adminToken;
  let managerToken;
  let employeeToken;
  let crossDeptEmployeeId;

  beforeEach(async () => {
    await setupTestDb();
    // 種子資料已含 employee 的待審申請，清空以利本區塊斷言待審清單內容的確定性。
    await testPool.query(`DELETE FROM ${type.table}`);
    adminToken = await loginAndGetToken('admin@demo.com', 'Admin123!');
    managerToken = await loginAndGetToken('manager@demo.com', 'Manager123!');
    employeeToken = await loginAndGetToken('employee@demo.com', 'Employee123!');

    const crossDept = await testPool.query(
      `INSERT INTO users (name, email, password_hash, role, department_id)
       VALUES ('跨部門員工', 'cross-dept-review@test.local', 'x', 'employee', 2) RETURNING id`
    );
    crossDeptEmployeeId = crossDept.rows[0].id;
  });

  it('manager 審核同部門申請 → 200', async () => {
    const id = await insertRawRequest(type, 3);
    const res = await request(app)
      .patch(type.reviewPath(id))
      .set('Authorization', `Bearer ${managerToken}`)
      .send({ action: 'approve' });
    expect(res.status).toBe(200);
  });

  it('manager 審核跨部門申請 → 403，狀態未變更', async () => {
    const id = await insertRawRequest(type, crossDeptEmployeeId);
    const res = await request(app)
      .patch(type.reviewPath(id))
      .set('Authorization', `Bearer ${managerToken}`)
      .send({ action: 'approve' });
    expect(res.status).toBe(403);

    const check = await testPool.query(`SELECT status FROM ${type.table} WHERE id = $1`, [id]);
    expect(check.rows[0].status).toBe('pending');
  });

  it('admin 審核任意部門 → 200', async () => {
    const id = await insertRawRequest(type, crossDeptEmployeeId);
    const res = await request(app)
      .patch(type.reviewPath(id))
      .set('Authorization', `Bearer ${adminToken}`)
      .send({ action: 'approve' });
    expect(res.status).toBe(200);
  });

  it('employee 呼叫審核端點 → 403', async () => {
    const id = await insertRawRequest(type, 3);
    const res = await request(app)
      .patch(type.reviewPath(id))
      .set('Authorization', `Bearer ${employeeToken}`)
      .send({ action: 'approve' });
    expect(res.status).toBe(403);
  });

  it('manager 審核自己的申請 → 403', async () => {
    const id = await insertRawRequest(type, 2);
    const res = await request(app)
      .patch(type.reviewPath(id))
      .set('Authorization', `Bearer ${managerToken}`)
      .send({ action: 'approve' });
    expect(res.status).toBe(403);
  });

  it('admin 審核自己的申請 → 200（唯一管理者無代理人，豁免自審限制）', async () => {
    const id = await insertRawRequest(type, 1);
    const res = await request(app)
      .patch(type.reviewPath(id))
      .set('Authorization', `Bearer ${adminToken}`)
      .send({ action: 'approve' });
    expect(res.status).toBe(200);

    const check = await testPool.query(`SELECT status, reviewer_id FROM ${type.table} WHERE id = $1`, [id]);
    expect(check.rows[0].status).toBe('approved');
    expect(check.rows[0].reviewer_id).toBe(1);
  });

  it('manager 的待審清單僅含所屬部門且不含自己送出的申請', async () => {
    await insertRawRequest(type, 3);
    await insertRawRequest(type, crossDeptEmployeeId);
    await insertRawRequest(type, 2);

    const res = await request(app).get(type.pendingPath).set('Authorization', `Bearer ${managerToken}`);
    expect(res.status).toBe(200);
    expect(res.body.requests).toHaveLength(1);
    expect(res.body.requests[0].user_id).toBe(3);
  });

  it('admin 的待審清單含全公司、也含自己送出的申請（唯一管理者無代理人可審）', async () => {
    await insertRawRequest(type, 3);
    await insertRawRequest(type, crossDeptEmployeeId);
    await insertRawRequest(type, 1);

    const res = await request(app).get(type.pendingPath).set('Authorization', `Bearer ${adminToken}`);
    expect(res.status).toBe(200);
    const userIds = res.body.requests.map((r) => r.user_id).sort((a, b) => a - b);
    expect(userIds).toEqual([1, 3, crossDeptEmployeeId].sort((a, b) => a - b));
  });

  it('待審清單每筆含申請人姓名與部門名稱', async () => {
    await insertRawRequest(type, 3);
    const res = await request(app).get(type.pendingPath).set('Authorization', `Bearer ${managerToken}`);
    expect(res.status).toBe(200);
    expect(res.body.requests[0].applicant_name).toBe('一般員工');
    expect(res.body.requests[0].department_name).toBe('資訊部');
  });

  it('employee 呼叫待審清單 → 403', async () => {
    const res = await request(app).get(type.pendingPath).set('Authorization', `Bearer ${employeeToken}`);
    expect(res.status).toBe(403);
  });

  it('無待審申請時 → 200 且為空陣列（非 404）', async () => {
    const res = await request(app).get(type.pendingPath).set('Authorization', `Bearer ${managerToken}`);
    expect(res.status).toBe(200);
    expect(res.body.requests).toEqual([]);
  });
});
