-- ========================================================================
-- 002_hr_expansion.sql
-- 出勤/假別/員工資訊擴充：到職日、分機號碼、假日出勤狀態、國定假日表
-- 全部使用 IF NOT EXISTS／ADD COLUMN IF NOT EXISTS，可重複執行（migrate.js 每次全跑）
-- ========================================================================

-- users：到職日（特休年資基準，預設當天，供既有帳號回填）、分機號碼（員工資訊通訊錄用）
ALTER TABLE users ADD COLUMN IF NOT EXISTS hire_date DATE NOT NULL DEFAULT CURRENT_DATE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS extension_number VARCHAR(20);

-- attendances：新增 holiday_work 狀態，區分「非工作日出勤」與一般 normal/late/absent
ALTER TABLE attendances DROP CONSTRAINT IF EXISTS attendances_status_check;
ALTER TABLE attendances ADD CONSTRAINT attendances_status_check
  CHECK (status IN ('normal', 'late', 'absent', 'holiday_work'));

-- holidays：國定假日，admin 可透過後台維護（未來年度不需改 code 部署）
CREATE TABLE IF NOT EXISTS holidays (
  holiday_date  DATE PRIMARY KEY,
  name          VARCHAR(100) NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
