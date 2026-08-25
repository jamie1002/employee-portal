-- ========================================================================
-- 008_attendance_raw_only.sql
-- v1.5：attendances 改為只保存原始打卡事實，不再由補打卡核准覆蓋。
-- 還原 v1.4 的 original_punch_in_time／original_punch_out_time 備份回
-- punch_in_time／punch_out_time，還原後即可移除這兩欄（生效值改由
-- app/services/attendance_effective.py 於讀取時 join 已核准申請單即時算出，
-- 見 README「出勤資料純衍生」技術決策）。
--
-- 可重複執行：整段包在 DO $$ ... $$ 內，先檢查 original_punch_in_time 欄位
-- 是否還存在，欄位已被移除（表示這支 migration 先前已套用過）就整段跳過，
-- 避免第二次執行時因為欄位已不存在而拋出 UndefinedColumnError
-- （見 CLAUDE.md／memory「migrations 必須冪等」的既有教訓）。
-- ========================================================================

DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name = 'attendances' AND column_name = 'original_punch_in_time'
  ) THEN

    -- 還原規則（逐欄獨立判斷，因為上下班兩側可能只有一側被補打卡核准覆蓋過）：
    -- original_* 有值 → 那就是真正的打卡時間，還原回去；
    -- original_* 為 NULL 但目前 punch_* 有值 → 代表當初由核准直接寫入、
    --   那天根本沒有真正打過卡，還原後應為 NULL。
    -- 兩者用同一個 UPDATE 完成：punch_* 直接指定為 original_*（NULL 或還原值皆可）。
    --
    -- status／work_hours 沒有保存原始版本可還原（v1.4 從未落地保存覆蓋前的
    -- 狀態與工時），這裡只能是最佳努力：若還原後 punch_in_time 變成 NULL
    -- （代表那天根本沒打卡），status 改回 'absent'、work_hours 清空；若還原後
    -- punch_in_time 仍有值（真的有打卡，只是下班卡或其中一側被覆蓋過），
    -- status／work_hours 維持目前的值，不強行推算。
    -- 展示環境每次 POST /api/demo/reset 都會由 seed＋backfill 重新產生正確資料，
    -- 這裡只需要處理既有開發／測試資料庫殘留的資料即可。
    UPDATE attendances
    SET punch_in_time  = original_punch_in_time,
        punch_out_time = original_punch_out_time,
        status     = CASE WHEN original_punch_in_time IS NULL THEN 'absent' ELSE status END,
        work_hours = CASE WHEN original_punch_in_time IS NULL THEN NULL ELSE work_hours END
    WHERE original_punch_in_time  IS DISTINCT FROM punch_in_time
       OR original_punch_out_time IS DISTINCT FROM punch_out_time;

    ALTER TABLE attendances DROP COLUMN original_punch_in_time;
    ALTER TABLE attendances DROP COLUMN original_punch_out_time;

  END IF;
END $$;
