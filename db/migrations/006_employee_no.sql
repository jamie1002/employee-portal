-- ========================================================================
-- 006_employee_no.sql
-- 批次三 #22：員工編號（employee_no），格式 EMP<年份><序號 3 碼>，如 EMP2026001
-- 可重複執行
-- ========================================================================

ALTER TABLE users ADD COLUMN IF NOT EXISTS employee_no VARCHAR(20);
CREATE UNIQUE INDEX IF NOT EXISTS users_employee_no_key ON users (employee_no) WHERE employee_no IS NOT NULL;
CREATE SEQUENCE IF NOT EXISTS employee_no_seq START 1;

-- 既有帳號依 id 序回填（僅補這支遷移檔第一次套用當下就已存在、尚未有編號的帳號；
-- 展示種子資料的 8 個帳號固定編號則直接寫在 001_seed.sql，每次展示重置都保持穩定，
-- 不吃這裡的動態年份）。用 CTE 先固定取號順序，避免子查詢重複求值時序號跳號。
WITH numbered AS (
  SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS rn
  FROM users
  WHERE employee_no IS NULL
)
UPDATE users u
SET employee_no = 'EMP' || EXTRACT(YEAR FROM CURRENT_DATE)::int || lpad(numbered.rn::text, 3, '0')
FROM numbered
WHERE u.id = numbered.id;

-- 序列接續在既有回填筆數之後，避免下一筆新增使用者撞號。
SELECT setval('employee_no_seq', GREATEST((SELECT COUNT(*) FROM users), 1));
