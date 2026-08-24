-- ========================================================================
-- 005_demo_clock.sql
-- 展示用可調虛擬時鐘（見 v1.3 批次三 #19）：儲存「設定當下的真實時間」與
-- 「當時設定的虛擬時間」，兩者差即為 offset，供 get_virtual_now() 換算。
-- 恆為單列（id 固定為 1），比照 system_settings 的設計慣例。
--
-- 同時拆掉 attendances 的 updated_at 自動觸發器：觸發器內部呼叫 SQL 的 now()，
-- 不知道虛擬時間偏移量，若保留會讓「打卡時間是虛擬的 8/26，updated_at 卻是
-- 真實的今天」這種穿幫畫面出現。改由應用層在寫入當下明確帶入 get_virtual_now()
-- 算出的值（見 backend/app/repositories/attendance.py 的呼叫端）。
-- ========================================================================

CREATE TABLE IF NOT EXISTS demo_clock (
  id             INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  real_anchor    TIMESTAMPTZ NOT NULL,
  virtual_anchor TIMESTAMPTZ NOT NULL,
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

DROP TRIGGER IF EXISTS trg_attendances_updated_at ON attendances;
