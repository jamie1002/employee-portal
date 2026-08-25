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
  system_settings,
  holidays
RESTART IDENTITY CASCADE;

-- ------------------------------------------------------------------------
-- 系統設定
-- ------------------------------------------------------------------------
INSERT INTO system_settings (id, work_start_time, work_end_time, grace_period_minutes)
VALUES (1, '09:00', '18:00', 10);

-- ------------------------------------------------------------------------
-- 展示用虛擬時鐘（見批次三 #19）：demo_clock 刻意不在上方 TRUNCATE 清單內
-- （它是恆為單列的設定表，不是「業務資料」），故用 UPSERT 而非 INSERT，每次
-- 重置展示資料都會把偏移量重設回預設值 2026-08-24 09:00（Asia/Taipei）。
-- ------------------------------------------------------------------------
INSERT INTO demo_clock (id, real_anchor, virtual_anchor)
VALUES (1, now(), (TIMESTAMP '2026-08-24 09:00:00') AT TIME ZONE 'Asia/Taipei')
ON CONFLICT (id) DO UPDATE SET
  real_anchor = EXCLUDED.real_anchor,
  virtual_anchor = EXCLUDED.virtual_anchor,
  updated_at = now();

-- ------------------------------------------------------------------------
-- 部門（先建立、manager_id 稍後回填）
-- ------------------------------------------------------------------------
INSERT INTO departments (id, name) VALUES
  (1, '資訊部'),
  (2, '行政部');

-- ------------------------------------------------------------------------
-- 使用者（密碼雜湊由 __ADMIN_HASH__ / __MANAGER_HASH__ / __EMPLOYEE_HASH__ / __NEWHIRE_HASH__
-- 佔位，demoSeed.js 的 buildSeedSql() 會替換）
-- ------------------------------------------------------------------------
-- 三組展示帳號固定為 is_first_login = false：帳密須與 README 公告的值一致、
-- 任何訪客都能直接登入不被導向改密碼頁，改密碼流程改由「建立新員工帳號」體驗
-- （見 backend/src/services/auth.service.js 的 DEMO_ACCOUNT_EMAILS 鎖定，密碼亦不可經 API 變更）。
-- 到職日相對於展示用虛擬時鐘的預設「今天」（2026-08-24，見批次三 #19）回推，而非用
-- 資料庫的 CURRENT_DATE：demo_clock 每次重置都會回到這個固定日期，種子資料的年資
-- 級距（決定特休天數）才會是穩定、可預期的展示效果，不受實際重置當下的真實日期影響。
-- 另外新增 1 位主管、4 位員工，同樣錯開到職日。
-- employee_no 固定寫死（而非用 employee_no_seq 動態取號）：展示種子資料每次重置都
-- TRUNCATE 後重新 INSERT，若改用 nextval() 序號會跟著累加、每次重置編號都不一樣，
-- 展示效果就不穩定（見批次三 #20 歷史回填用固定亂數種子的同一考量）。
INSERT INTO users (id, name, email, password_hash, role, department_id, is_first_login, hire_date, extension_number, employee_no) VALUES
  (1, '系統管理者',   'admin@demo.com',    '__ADMIN_HASH__',    'admin',    NULL, false, (DATE '2026-08-24' - INTERVAL '5 years')::date,   '1000', 'EMP2026001'),
  (2, '部門主管',     'manager@demo.com',  '__MANAGER_HASH__',  'manager',  1,    false, (DATE '2026-08-24' - INTERVAL '4 years')::date,   '1001', 'EMP2026002'),
  (3, '一般員工',     'employee@demo.com', '__EMPLOYEE_HASH__', 'employee', 1,    false, (DATE '2026-08-24' - INTERVAL '18 months')::date, '2000', 'EMP2026003'),
  (4, '行政部主管',   'manager2@demo.com', '__NEWHIRE_HASH__',  'manager',  2,    true,  (DATE '2026-08-24' - INTERVAL '3 years')::date,   '1002', 'EMP2026004'),
  (5, '資訊部員工A',  'staff1@demo.com',   '__NEWHIRE_HASH__',  'employee', 1,    true,  (DATE '2026-08-24' - INTERVAL '8 months')::date,  '2001', 'EMP2026005'),
  (6, '資訊部員工B',  'staff2@demo.com',   '__NEWHIRE_HASH__',  'employee', 1,    true,  (DATE '2026-08-24' - INTERVAL '30 months')::date, '2002', 'EMP2026006'),
  (7, '行政部員工A',  'staff3@demo.com',   '__NEWHIRE_HASH__',  'employee', 2,    true,  (DATE '2026-08-24' - INTERVAL '6 years')::date,   '3001', 'EMP2026007'),
  (8, '行政部員工B',  'staff4@demo.com',   '__NEWHIRE_HASH__',  'employee', 2,    true,  DATE '2026-08-24',                                 NULL,   'EMP2026008');

-- 種子資料寫死 8 個編號後，序列必須手動接續，否則之後新增使用者從 1 起算會撞號。
SELECT setval('employee_no_seq', 8);

-- 回填兩個部門各自的主管
UPDATE departments SET manager_id = 2 WHERE id = 1;
UPDATE departments SET manager_id = 4 WHERE id = 2;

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
-- 國定假日（2026 年，依行政院人事行政總處 115 年辦公日曆表）
-- 僅寫入 2026 年份，之後年度須由 admin 透過後台管理介面手動新增
-- （政府年度公告本就需每年更新，寫死在 code 裡反而是更大的技術債）。
-- ------------------------------------------------------------------------
INSERT INTO holidays (holiday_date, name) VALUES
  ('2026-01-01', '元旦'),
  ('2026-02-16', '春節（除夕）'),
  ('2026-02-17', '春節（初一）'),
  ('2026-02-18', '春節（初二）'),
  ('2026-02-19', '春節（初三）'),
  ('2026-02-28', '和平紀念日'),
  ('2026-04-04', '兒童節'),
  ('2026-04-05', '民族掃墓節'),
  ('2026-05-01', '勞動節'),
  ('2026-06-19', '端午節'),
  ('2026-09-25', '中秋節'),
  ('2026-09-28', '教師節'),
  ('2026-10-10', '國慶日'),
  ('2026-10-25', '台灣光復暨金門古寧頭大捷紀念日'),
  ('2026-12-25', '行憲紀念日');

-- ------------------------------------------------------------------------
-- 示範出勤紀錄（近兩週，employee 帳號，含至少一筆遲到）
-- ------------------------------------------------------------------------
-- work_hours 由 demoSeed.js 以真正的 calculateWorkHours() 算出後注入（__NORMAL_WORK_HOURS__ /
-- __LATE_WORK_HOURS__），不手算 literal，確保種子資料永遠跟工時計算規則同步。
-- v1.5 起 attendances 只保存原始打卡事實（不再有 original_punch_* 備份欄位），
-- 這些都是「真正打過卡」的示範資料。
INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
SELECT
  3,
  d::date,
  (d::date + TIME '09:05:00') AT TIME ZONE 'Asia/Taipei',
  (d::date + TIME '18:10:00') AT TIME ZONE 'Asia/Taipei',
  'normal',
  __NORMAL_WORK_HOURS__
FROM generate_series(DATE '2026-08-24' - INTERVAL '13 days', DATE '2026-08-24' - INTERVAL '1 day', INTERVAL '1 day') AS d
WHERE EXTRACT(ISODOW FROM d) < 6;

-- 覆蓋其中一天為遲到示範（實際打卡就是 09:25，非補打卡覆蓋）
UPDATE attendances
SET punch_in_time = (punch_date + TIME '09:25:00') AT TIME ZONE 'Asia/Taipei',
    status = 'late',
    work_hours = __LATE_WORK_HOURS__
WHERE user_id = 3
  AND punch_date = (
    SELECT MIN(punch_date) FROM attendances WHERE user_id = 3
  );

-- v1.5 批 F：8/10（週一，近兩週示範出勤區塊之外）獨立劇本——當天早上身體不適
-- 送了病假申請（見下方 leave_requests），但被主管駁回、未獲准假，所以當天仍然
-- 到班，只是比平常晚（10:40），對照「病假被駁回」與「出勤仍正常判定為遲到」
-- 兩者要能同時成立且互不矛盾。
INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status, work_hours)
VALUES (
  3, DATE '2026-08-10',
  (DATE '2026-08-10' + TIME '10:40:00') AT TIME ZONE 'Asia/Taipei',
  (DATE '2026-08-10' + TIME '18:10:00') AT TIME ZONE 'Asia/Taipei',
  'late', __SICK_DAY_LATE_WORK_HOURS__
);

-- v1.5 批 F：8/17（週一，rn=5）獨立劇本——忘記打上班卡，直到中午才臨時補打
-- （14:20），下班打卡後系統正確判定遲到；員工回頭送出補打卡申請要求更正為
-- 實際到公司的時間（見下方 punch_requests 的 rn=5，pending）。這裡覆蓋近兩週
-- 示範出勤區塊原本套用的預設 09:05/18:10，改成這個劇本專屬的打卡時間。
UPDATE attendances
SET punch_in_time = (punch_date + TIME '14:20:00') AT TIME ZONE 'Asia/Taipei',
    status = 'late',
    work_hours = __FORGOT_PUNCH_WORK_HOURS__
WHERE user_id = 3 AND punch_date = DATE '2026-08-17';

-- ------------------------------------------------------------------------
-- 示範申請單：補打卡 / 請假 / 加班（各狀態皆有樣本）
-- ------------------------------------------------------------------------
-- 日期一律改用「往前／往後數第 N 個工作日」而非「往前／往後數 N 天」：後者若剛好落在
-- 週六日（如 2026-08-24 重置時 DATE '2026-08-24' - 8 天會落在週日 8/16），示範資料的補打卡
-- 目標日期會是非工作日，補打卡申請單上看起來就很奇怪（見 v1.3 批次二 #13）。
-- workdays_past／workdays_future 各自算出 DATE '2026-08-24' 前後 60 天內、排除週六日與
-- holidays 表的工作日清單，供下方以 OFFSET 取第 N 個（0-indexed，故第 N 個工作日用
-- OFFSET N-1）。
-- v1.5 批 F：所有申請單一律明確指定 created_at（不再落到 DEFAULT now() 的真實
-- 牆鐘時間），且保證 created_at < reviewed_at——v1.4 曾因為漏指定 created_at，
-- 展示重置後畫面上出現「送出 8/25、審核 8/12」這種時序倒置的矛盾（見批 0 修正的
-- pytest schema 問題以外另一個獨立教訓，不可重蹈覆轍）。
WITH workdays_past AS (
  SELECT d::date AS workday, ROW_NUMBER() OVER (ORDER BY d DESC) AS rn
  FROM generate_series(DATE '2026-08-24' - 60, DATE '2026-08-24' - 1, INTERVAL '1 day') AS d
  WHERE EXTRACT(ISODOW FROM d) < 6
    AND NOT EXISTS (SELECT 1 FROM holidays h WHERE h.holiday_date = d::date)
)
-- rn=5（8/17，待審核）：真實動線——當天忘記打上班卡，直到中午才臨時打卡
-- （見上方 attendances 的 __FORGOT_PUNCH_WORK_HOURS__ 覆蓋，14:20 到班、判定
-- 遲到），下班打卡後系統跳出遲到狀態，員工回頭申請把上班時間補正為實際到公司
-- 的時間（09:03）——符合系統規則（沒有上班卡就無法打下班卡），也符合使用者
-- 描述的「先隨便打、下班才發現遲到、再送補打卡申請」動線。
-- rn=8（8/12，已核准補上下班卡）：系統當機、當天沒有真正打卡，v1.5 起核准
-- 不再覆寫 attendances（見 README「出勤資料純衍生」技術決策），生效值改由
-- attendance_effective.py 讀取時直接依據這筆已核准補打卡即時算出。
INSERT INTO punch_requests (user_id, target_date, type, requested_in_time, requested_out_time, reason, status, reviewer_id, review_note, reviewed_at, created_at)
SELECT 3, workday, 'in', (workday + TIME '09:03:00') AT TIME ZONE 'Asia/Taipei', NULL,
       '中午才發現忘記打上班卡，實際上午 09:03 即已到公司，懇請更正', 'pending',
       NULL::int, NULL::text, NULL::timestamptz,
       (workday + TIME '18:20:00') AT TIME ZONE 'Asia/Taipei'
FROM workdays_past WHERE rn = 5
UNION ALL
SELECT 3, workday, 'both',
       (workday + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '18:00:00') AT TIME ZONE 'Asia/Taipei',
       '系統當機導致無法打卡', 'approved', 2, '確認當日確實有到班，予以核准',
       (workday + TIME '19:00:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '18:30:00') AT TIME ZONE 'Asia/Taipei'
FROM workdays_past WHERE rn = 8;

WITH workdays_past AS (
  SELECT d::date AS workday, ROW_NUMBER() OVER (ORDER BY d DESC) AS rn
  FROM generate_series(DATE '2026-08-24' - 60, DATE '2026-08-24' - 1, INTERVAL '1 day') AS d
  WHERE EXTRACT(ISODOW FROM d) < 6
    AND NOT EXISTS (SELECT 1 FROM holidays h WHERE h.holiday_date = d::date)
), workdays_future AS (
  SELECT d::date AS workday, ROW_NUMBER() OVER (ORDER BY d ASC) AS rn
  FROM generate_series(DATE '2026-08-24' + 1, DATE '2026-08-24' + 60, INTERVAL '1 day') AS d
  WHERE EXTRACT(ISODOW FROM d) < 6
    AND NOT EXISTS (SELECT 1 FROM holidays h WHERE h.holiday_date = d::date)
)
-- future rn=3（8/27，待審核特休）：提前幾天申請未來的休假，是最常見的真實動線。
-- past rn=10（8/10，已駁回病假）：病假駁回 + 當天仍到班只是較晚（見上方
-- attendances 的 __SICK_DAY_LATE_WORK_HOURS__），兩者要能同時成立——早上身體
-- 不適先送病假申請，主管認為未附就醫證明予以駁回，員工仍照常（較晚）到班。
INSERT INTO leave_requests (user_id, leave_type, start_time, end_time, hours, reason, status, reviewer_id, review_note, reviewed_at, created_at)
SELECT 3, '特別休假',
       (workday + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '18:00:00') AT TIME ZONE 'Asia/Taipei',
       8, '安排個人行程', 'pending', NULL::int, NULL::text, NULL::timestamptz,
       ((workday - 3) + TIME '10:00:00') AT TIME ZONE 'Asia/Taipei'
FROM workdays_future WHERE rn = 3
UNION ALL
SELECT 3, '病假',
       (workday + TIME '09:00:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '13:00:00') AT TIME ZONE 'Asia/Taipei',
       3, '感冒就醫', 'rejected', 2, '未檢附就醫證明，予以駁回',
       (workday + INTERVAL '1 day' + TIME '09:30:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '08:30:00') AT TIME ZONE 'Asia/Taipei'
FROM workdays_past WHERE rn = 10;

-- 加班申請三種狀態皆有樣本：rn=1（已核准）、rn=2（待審核）、rn=3（已駁回）。
-- v1.6 批 C：開始／結束時刻與時數不再手寫 literal，改由 demoSeed 依當天出勤
-- （09:05 上班）用 compute_overtime_eligible_start() 與 calculate_overtime_hours()
-- 實際算出——v1.5 開發期間寫死 18:30／18:00 這類時刻，恰好早於正確算出的最早
-- 可申請時間（18:35），導致種子資料自己過不了系統剛加上的加班起算點防呆。
WITH workdays_past AS (
  SELECT d::date AS workday, ROW_NUMBER() OVER (ORDER BY d DESC) AS rn
  FROM generate_series(DATE '2026-08-24' - 60, DATE '2026-08-24' - 1, INTERVAL '1 day') AS d
  WHERE EXTRACT(ISODOW FROM d) < 6
    AND NOT EXISTS (SELECT 1 FROM holidays h WHERE h.holiday_date = d::date)
)
INSERT INTO overtime_requests (user_id, start_time, end_time, hours, reason, status, reviewer_id, review_note, reviewed_at, created_at)
SELECT 3,
       (workday + TIME '__OVERTIME_START__:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '__OVERTIME_2H_END__:00') AT TIME ZONE 'Asia/Taipei',
       __OVERTIME_2H_HOURS__, '月結報表製作', 'approved', 2, '加班內容確認無誤，予以核准',
       (workday + TIME '21:00:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '17:30:00') AT TIME ZONE 'Asia/Taipei'
FROM workdays_past WHERE rn = 1
UNION ALL
SELECT 3,
       (workday + TIME '__OVERTIME_START__:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '__OVERTIME_2H_END__:00') AT TIME ZONE 'Asia/Taipei',
       __OVERTIME_2H_HOURS__, '專案上線前準備', 'pending', NULL::int, NULL::text, NULL::timestamptz,
       (workday + TIME '17:00:00') AT TIME ZONE 'Asia/Taipei'
FROM workdays_past WHERE rn = 2
UNION ALL
SELECT 3,
       (workday + TIME '__OVERTIME_START__:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '__OVERTIME_1H_END__:00') AT TIME ZONE 'Asia/Taipei',
       __OVERTIME_1H_HOURS__, '事由待確認', 'rejected', 2, '事由不夠具體，請重新提出並補充實際工作內容',
       (workday + INTERVAL '1 day' + TIME '10:00:00') AT TIME ZONE 'Asia/Taipei',
       (workday + TIME '17:45:00') AT TIME ZONE 'Asia/Taipei'
FROM workdays_past WHERE rn = 3;

-- ------------------------------------------------------------------------
-- 示範會議室預約（未來三天）
-- ------------------------------------------------------------------------
INSERT INTO room_bookings (room_id, user_id, title, start_time, end_time, status)
VALUES
  (1, 2, '部門週會',
   (DATE '2026-08-24' + INTERVAL '1 day' + TIME '10:00:00') AT TIME ZONE 'Asia/Taipei',
   (DATE '2026-08-24' + INTERVAL '1 day' + TIME '11:00:00') AT TIME ZONE 'Asia/Taipei',
   'confirmed'),
  (2, 3, '客戶討論',
   (DATE '2026-08-24' + INTERVAL '2 days' + TIME '14:00:00') AT TIME ZONE 'Asia/Taipei',
   (DATE '2026-08-24' + INTERVAL '2 days' + TIME '15:00:00') AT TIME ZONE 'Asia/Taipei',
   'confirmed');
