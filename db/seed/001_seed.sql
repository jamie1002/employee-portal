-- ========================================================================
-- 001_seed.sql
-- 展示用種子資料：部門、三組展示帳號、系統設定、四個場地、示範業務資料
-- 密碼雜湊由 db/scripts/seed.js 以 bcryptjs 動態產生後注入，本檔不含明文密碼
-- 可重複執行：先清空業務資料表再寫入
-- ========================================================================

-- 清空既有資料（保留資料表結構），依外鍵相依順序清空
TRUNCATE TABLE
  room_bookings,
  overtime_requests,
  leave_requests,
  punch_requests,
  attendances,
  rooms,
  users,
  departments,
  system_settings
RESTART IDENTITY CASCADE;

-- ------------------------------------------------------------------------
-- 系統設定
-- ------------------------------------------------------------------------
INSERT INTO system_settings (id, work_start_time, work_end_time, grace_period_minutes)
VALUES (1, '09:00', '18:00', 10);

-- ------------------------------------------------------------------------
-- 部門（先建立、manager_id 稍後回填）
-- ------------------------------------------------------------------------
INSERT INTO departments (id, name) VALUES
  (1, '資訊部'),
  (2, '行政部');

-- ------------------------------------------------------------------------
-- 使用者（密碼雜湊由 __ADMIN_HASH__ / __MANAGER_HASH__ / __EMPLOYEE_HASH__ 佔位，seed.js 會替換）
-- ------------------------------------------------------------------------
-- 三組展示帳號固定為 is_first_login = false：帳密須與 README 公告的值一致、
-- 任何訪客都能直接登入不被導向改密碼頁，改密碼流程改由「建立新員工帳號」體驗
-- （見 backend/src/services/auth.service.js 的 DEMO_ACCOUNT_EMAILS 鎖定，密碼亦不可經 API 變更）。
INSERT INTO users (id, name, email, password_hash, role, department_id, is_first_login) VALUES
  (1, '系統管理者', 'admin@demo.com',    '__ADMIN_HASH__',    'admin',    NULL, false),
  (2, '部門主管',   'manager@demo.com',  '__MANAGER_HASH__',  'manager',  1,    false),
  (3, '一般員工',   'employee@demo.com', '__EMPLOYEE_HASH__', 'employee', 1,    false);

-- 回填資訊部的主管
UPDATE departments SET manager_id = 2 WHERE id = 1;

SELECT setval('users_id_seq', (SELECT MAX(id) FROM users));
SELECT setval('departments_id_seq', (SELECT MAX(id) FROM departments));

-- ------------------------------------------------------------------------
-- 場地
-- ------------------------------------------------------------------------
INSERT INTO rooms (id, name, capacity, location_info) VALUES
  (1, '大會議室',   20, '附投影與視訊設備'),
  (2, '小會議室 1',  6, NULL),
  (3, '小會議室 2',  6, NULL),
  (4, '交誼廳',     15, '開放空間，活動或放鬆交流');

SELECT setval('rooms_id_seq', (SELECT MAX(id) FROM rooms));

-- ------------------------------------------------------------------------
-- 示範出勤紀錄（近兩週，employee 帳號，含至少一筆遲到）
-- ------------------------------------------------------------------------
INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
SELECT
  3,
  d::date,
  (d::date + TIME '09:05:00') AT TIME ZONE 'Asia/Taipei',
  (d::date + TIME '18:10:00') AT TIME ZONE 'Asia/Taipei',
  'normal',
  9.08
FROM generate_series(CURRENT_DATE - INTERVAL '13 days', CURRENT_DATE - INTERVAL '1 day', INTERVAL '1 day') AS d
WHERE EXTRACT(ISODOW FROM d) < 6;

-- 覆蓋其中一天為遲到示範
UPDATE attendances
SET punch_in_time = (punch_date + TIME '09:25:00') AT TIME ZONE 'Asia/Taipei', status = 'late'
WHERE user_id = 3
  AND punch_date = (
    SELECT MIN(punch_date) FROM attendances WHERE user_id = 3
  );

-- ------------------------------------------------------------------------
-- 示範申請單：補打卡 / 請假 / 加班（各狀態皆有樣本）
-- ------------------------------------------------------------------------
INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, requested_out_time, reason, status)
VALUES
  (3, CURRENT_DATE - INTERVAL '5 days', 'in',
   (CURRENT_DATE - INTERVAL '5 days' + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei', NULL,
   '忘記打卡，當日確實有到公司上班', 'pending'),
  (3, CURRENT_DATE - INTERVAL '8 days', 'both',
   (CURRENT_DATE - INTERVAL '8 days' + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei',
   (CURRENT_DATE - INTERVAL '8 days' + TIME '18:00:00') AT TIME ZONE 'Asia/Taipei',
   '系統當機導致無法打卡', 'approved');

INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason, status)
VALUES
  (3, '特別休假',
   (CURRENT_DATE + INTERVAL '3 days' + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei',
   (CURRENT_DATE + INTERVAL '3 days' + TIME '18:00:00') AT TIME ZONE 'Asia/Taipei',
   9, '安排個人行程', 'pending'),
  (3, '病假',
   (CURRENT_DATE - INTERVAL '10 days' + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei',
   (CURRENT_DATE - INTERVAL '10 days' + TIME '13:00:00') AT TIME ZONE 'Asia/Taipei',
   4, '感冒就醫', 'rejected');

INSERT INTO overtime_requests (user_id, start_time, end_time, hours, reason, status)
VALUES
  (3,
   (CURRENT_DATE - INTERVAL '2 days' + TIME '18:00:00') AT TIME ZONE 'Asia/Taipei',
   (CURRENT_DATE - INTERVAL '2 days' + TIME '20:00:00') AT TIME ZONE 'Asia/Taipei',
   2, '專案上線前準備', 'pending');

-- ------------------------------------------------------------------------
-- 示範會議室預約（未來三天）
-- ------------------------------------------------------------------------
INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
VALUES
  (1, 2, '部門週會',
   (CURRENT_DATE + INTERVAL '1 day' + TIME '10:00:00') AT TIME ZONE 'Asia/Taipei',
   (CURRENT_DATE + INTERVAL '1 day' + TIME '11:00:00') AT TIME ZONE 'Asia/Taipei',
   'confirmed'),
  (2, 3, '客戶討論',
   (CURRENT_DATE + INTERVAL '2 days' + TIME '14:00:00') AT TIME ZONE 'Asia/Taipei',
   (CURRENT_DATE + INTERVAL '2 days' + TIME '15:00:00') AT TIME ZONE 'Asia/Taipei',
   'confirmed');
