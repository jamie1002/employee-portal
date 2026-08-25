-- ========================================================================
-- 009_attendance_note.sql
-- v1.6：當日出勤備註欄位
-- 可重複執行
-- ========================================================================

-- 晚下班提示彈窗選擇「算作處理私人事務」時，系統寫入固定文字到當日出勤列
-- （見 app/services/attendance.py 的 mark_today_note()），供人資列印出勤紀錄時
-- 查核該員工當天留那麼晚的原因；核准補打卡不會覆寫既有備註（upsert_attendance()
-- 的 UPDATE 不含 note 欄位）。
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS note TEXT;
