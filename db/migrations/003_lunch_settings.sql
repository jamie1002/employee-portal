-- ========================================================================
-- 003_lunch_settings.sql
-- 午休區間改為 system_settings 的可設定欄位（原本寫死在 attendance.service.js /
-- leaveHours.service.js 的 12:00–13:00 常數），供 v1.3 §4.3 請假時數扣除午休、
-- §4.3.16 出勤浮動午休計算共用同一組基準值。
-- ========================================================================

ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS lunch_start_time TIME NOT NULL DEFAULT '12:00';
ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS lunch_end_time   TIME NOT NULL DEFAULT '13:00';
