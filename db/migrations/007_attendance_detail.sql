-- ========================================================================
-- 007_attendance_detail.sql
-- v1.4：早退標記與原始打卡時間保留
-- 可重複執行
-- ========================================================================

-- is_early_leave 獨立布林欄位，不擴充 status 列舉值：同一天可能「遲到」又「早退」，
-- 若塞進單一 status 只能二選一顯示，會遺失資訊（見 v1.4 使用者決策）。
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS is_early_leave BOOLEAN NOT NULL DEFAULT false;

-- 補打卡核准後 upsert_attendance() 會直接覆蓋 punch_in_time／punch_out_time，
-- 原始打卡時間從此無從還原；新增 original_* 保留當天實際打卡的原始值，
-- 供「匯出原始出勤資料」功能使用。
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS original_punch_in_time  TIMESTAMPTZ;
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS original_punch_out_time TIMESTAMPTZ;

-- 一次性最佳努力回填：對「當天沒有已核准補打卡申請覆蓋過」的既有列，
-- 直接把現有的 punch_in_time／punch_out_time 視為原始值複製過去。
-- 這只是近似值——若某筆列其實是舊資料被補打卡覆蓋過，但本次遷移套用當下
-- 已無法分辨，兩欄仍會被填成覆蓋後的值，並非真正的原始打卡時間。
UPDATE attendances a
SET original_punch_in_time  = COALESCE(a.original_punch_in_time, a.punch_in_time),
    original_punch_out_time = COALESCE(a.original_punch_out_time, a.punch_out_time)
WHERE NOT EXISTS (
  SELECT 1 FROM punch_requests pr
  WHERE pr.user_id = a.user_id
    AND pr.target_date = a.punch_date
    AND pr.status = 'approved'
);
