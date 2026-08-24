-- ========================================================================
-- 004_leave_attendance_status.sql
-- 請假核准後比照補打卡的 UPSERT 覆蓋邏輯反映在出勤紀錄（見 v1.3 批次二 #12），
-- 新增 attendances.status 的 'on_leave' 列舉值。
-- ========================================================================

ALTER TABLE attendances DROP CONSTRAINT IF EXISTS attendances_status_check;
ALTER TABLE attendances ADD CONSTRAINT attendances_status_check
  CHECK (status IN ('normal', 'late', 'absent', 'holiday_work', 'on_leave'));
