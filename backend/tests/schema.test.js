import { describe, it, expect, beforeEach } from 'vitest';
import { testPool, setupTestDb } from './helpers/db.js';

const EXPECTED_TABLES = [
  'departments',
  'users',
  'system_settings',
  'attendances',
  'punch_requests',
  'leave_requests',
  'overtime_requests',
  'rooms',
  'room_bookings',
];

describe('資料庫 Schema', () => {
  beforeEach(async () => {
    await setupTestDb();
  });

  it('九張資料表全部存在', async () => {
    const res = await testPool.query(
      `SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'`
    );
    const tableNames = res.rows.map((r) => r.table_name);
    for (const table of EXPECTED_TABLES) {
      expect(tableNames).toContain(table);
    }
  });

  it('時間點欄位皆為 timestamp with time zone，不存在無時區欄位', async () => {
    const res = await testPool.query(`
      SELECT table_name, column_name, data_type
      FROM information_schema.columns
      WHERE table_schema = 'public'
        AND column_name IN (
          'punch_in_time', 'punch_out_time', 'requested_in_time', 'requested_out_time',
          'start_time', 'end_time', 'reviewed_at', 'created_at'
        )
    `);

    for (const row of res.rows) {
      expect(row.data_type, `${row.table_name}.${row.column_name}`).toBe(
        'timestamp with time zone'
      );
    }

    const untyped = await testPool.query(`
      SELECT table_name, column_name FROM information_schema.columns
      WHERE table_schema = 'public' AND data_type = 'timestamp without time zone'
    `);
    expect(untyped.rows).toEqual([]);
  });

  it('表定時間為 time、營業日為 date', async () => {
    const settingsCols = await testPool.query(`
      SELECT column_name, data_type FROM information_schema.columns
      WHERE table_name = 'system_settings' AND column_name IN ('work_start_time', 'work_end_time')
    `);
    for (const row of settingsCols.rows) {
      expect(row.data_type).toBe('time without time zone');
    }

    const dateCols = await testPool.query(`
      SELECT table_name, column_name, data_type FROM information_schema.columns
      WHERE column_name IN ('punch_date', 'target_date')
    `);
    for (const row of dateCols.rows) {
      expect(row.data_type).toBe('date');
    }
  });

  it('同一使用者同一天重複插入出勤紀錄拋出 23505，不同日期則皆成功', async () => {
    await expect(
      testPool.query(
        `INSERT INTO attendances (user_id, punch_date, status) VALUES (3, '2026-01-05', 'normal')`
      )
    ).resolves.toBeDefined();

    await expect(
      testPool.query(
        `INSERT INTO attendances (user_id, punch_date, status) VALUES (3, '2026-01-05', 'normal')`
      )
    ).rejects.toMatchObject({ code: '23505' });

    await expect(
      testPool.query(
        `INSERT INTO attendances (user_id, punch_date, status) VALUES (3, '2026-01-06', 'normal')`
      )
    ).resolves.toBeDefined();
  });

  it('直接插入重疊的已確認預約拋出 23P01', async () => {
    await testPool.query(`
      INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
      VALUES (1, 3, '既有會議', '2026-02-01T09:00:00+08:00', '2026-02-01T11:00:00+08:00', 'confirmed')
    `);

    await expect(
      testPool.query(`
        INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
        VALUES (1, 3, '重疊會議', '2026-02-01T10:00:00+08:00', '2026-02-01T12:00:00+08:00', 'confirmed')
      `)
    ).rejects.toMatchObject({ code: '23P01' });
  });

  it('首尾相接的預約成功插入（半開區間）', async () => {
    await testPool.query(`
      INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
      VALUES (1, 3, '既有會議', '2026-02-02T09:00:00+08:00', '2026-02-02T11:00:00+08:00', 'confirmed')
    `);

    await expect(
      testPool.query(`
        INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
        VALUES (1, 3, '接續會議', '2026-02-02T11:00:00+08:00', '2026-02-02T12:00:00+08:00', 'confirmed')
      `)
    ).resolves.toBeDefined();
  });

  it('既有時段狀態為 cancelled 時，同時段可再插入 confirmed', async () => {
    await testPool.query(`
      INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
      VALUES (1, 3, '已取消會議', '2026-02-03T09:00:00+08:00', '2026-02-03T11:00:00+08:00', 'cancelled')
    `);

    await expect(
      testPool.query(`
        INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
        VALUES (1, 3, '新會議', '2026-02-03T09:00:00+08:00', '2026-02-03T11:00:00+08:00', 'confirmed')
      `)
    ).resolves.toBeDefined();
  });

  it('刪除仍有成員的部門，成員保留且 department_id 為 NULL', async () => {
    const dept = await testPool.query(
      `INSERT INTO departments (name) VALUES ('臨時測試部') RETURNING id`
    );
    const deptId = dept.rows[0].id;

    const user = await testPool.query(
      `INSERT INTO users (name, email, password_hash, role, department_id)
       VALUES ('臨時使用者', 'temp-user@test.local', 'x', 'employee', $1) RETURNING id`,
      [deptId]
    );
    const userId = user.rows[0].id;

    await testPool.query(`DELETE FROM departments WHERE id = $1`, [deptId]);

    const check = await testPool.query(`SELECT department_id FROM users WHERE id = $1`, [userId]);
    expect(check.rows[0].department_id).toBeNull();
  });

  it('更新資料列後 updated_at 由觸發器自動變更', async () => {
    const before = await testPool.query(`SELECT id, updated_at FROM users WHERE email = 'employee@demo.com'`);
    const userId = before.rows[0].id;
    const beforeUpdatedAt = before.rows[0].updated_at;

    await new Promise((resolve) => setTimeout(resolve, 20));
    await testPool.query(`UPDATE users SET name = '一般員工（已更新）' WHERE id = $1`, [userId]);

    const after = await testPool.query(`SELECT updated_at FROM users WHERE id = $1`, [userId]);
    expect(new Date(after.rows[0].updated_at).getTime()).toBeGreaterThan(
      new Date(beforeUpdatedAt).getTime()
    );
  });

  it('種子資料：展示帳號、系統設定、場地、部門主管關聯皆正確', async () => {
    const users = await testPool.query(
      `SELECT email, role, is_first_login, password_hash, department_id FROM users ORDER BY id`
    );
    expect(users.rows).toHaveLength(8);
    expect(users.rows.map((u) => u.email)).toEqual([
      'admin@demo.com',
      'manager@demo.com',
      'employee@demo.com',
      'manager2@demo.com',
      'staff1@demo.com',
      'staff2@demo.com',
      'staff3@demo.com',
      'staff4@demo.com',
    ]);

    const DEMO_ACCOUNT_EMAILS = new Set(['admin@demo.com', 'manager@demo.com', 'employee@demo.com']);
    for (const u of users.rows) {
      // 三組固定展示帳號 is_first_login = false，讓一鍵代入按鈕能直接登入（見 SPEC.md §7）；
      // 其餘新增的示範員工是一般建立的帳號，維持預設 true，走正常首次登入改密碼流程。
      expect(u.is_first_login).toBe(!DEMO_ACCOUNT_EMAILS.has(u.email));
      expect(u.password_hash).toMatch(/^\$2[aby]\$/);
    }

    const settings = await testPool.query(`SELECT * FROM system_settings`);
    expect(settings.rows).toHaveLength(1);

    const rooms = await testPool.query(`SELECT * FROM rooms`);
    expect(rooms.rows).toHaveLength(4);

    const manager = users.rows.find((u) => u.email === 'manager@demo.com');
    const employee = users.rows.find((u) => u.email === 'employee@demo.com');
    expect(manager.department_id).toBe(employee.department_id);

    const dept = await testPool.query(`SELECT manager_id FROM departments WHERE id = $1`, [
      manager.department_id,
    ]);
    const managerRow = await testPool.query(`SELECT id FROM users WHERE email = 'manager@demo.com'`);
    expect(dept.rows[0].manager_id).toBe(managerRow.rows[0].id);
  });
});
