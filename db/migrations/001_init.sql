-- ========================================================================
-- 001_init.sql
-- 初始資料庫結構：全部 9 張資料表、索引、觸發器與約束
-- 本檔案定案後不再修改；後續變更一律新增編號遞增的遷移檔（見 SPEC.md §6.2、design.md 決策 5）
-- 全部 DDL 皆使用 IF NOT EXISTS 或等效防護，可重複執行
-- ========================================================================

-- 供 room_bookings 的排除約束使用（決策 3）
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 共用的 updated_at 自動更新觸發器函式
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ------------------------------------------------------------------------
-- departments
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS departments (
  id          SERIAL PRIMARY KEY,
  name        VARCHAR(100) NOT NULL,
  manager_id  INTEGER,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------------------
-- users
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  id              SERIAL PRIMARY KEY,
  name            VARCHAR(100) NOT NULL,
  email           VARCHAR(255) NOT NULL UNIQUE,
  password_hash   VARCHAR(255) NOT NULL,
  role            VARCHAR(20) NOT NULL CHECK (role IN ('admin', 'manager', 'employee')),
  department_id   INTEGER REFERENCES departments(id) ON DELETE SET NULL,
  is_first_login  BOOLEAN NOT NULL DEFAULT true,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- departments.manager_id 延遲加入外鍵，避免與 users 的建立順序互相依賴
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'departments_manager_id_fkey'
  ) THEN
    ALTER TABLE departments
      ADD CONSTRAINT departments_manager_id_fkey
      FOREIGN KEY (manager_id) REFERENCES users(id) ON DELETE SET NULL;
  END IF;
END $$;

-- ------------------------------------------------------------------------
-- system_settings（恆為單列，id 固定為 1）
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS system_settings (
  id                    INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  work_start_time       TIME NOT NULL DEFAULT '09:00',
  work_end_time         TIME NOT NULL DEFAULT '18:00',
  grace_period_minutes  INTEGER NOT NULL DEFAULT 10 CHECK (grace_period_minutes >= 0 AND grace_period_minutes <= 240),
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------------------
-- attendances
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS attendances (
  id              SERIAL PRIMARY KEY,
  user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  punch_date      DATE NOT NULL,
  punch_in_time   TIMESTAMPTZ,
  punch_out_time  TIMESTAMPTZ,
  status          VARCHAR(20) NOT NULL DEFAULT 'normal' CHECK (status IN ('normal', 'late', 'absent')),
  work_hours      NUMERIC(5,2),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT attendances_user_date_unique UNIQUE (user_id, punch_date)
);

-- ------------------------------------------------------------------------
-- punch_requests（補打卡申請）
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS punch_requests (
  id                  SERIAL PRIMARY KEY,
  user_id             INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  target_date         DATE NOT NULL,
  type                VARCHAR(10) NOT NULL CHECK (type IN ('in', 'out', 'both')),
  requested_in_time   TIMESTAMPTZ,
  requested_out_time  TIMESTAMPTZ,
  reason              TEXT NOT NULL,
  status              VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  reviewer_id         INTEGER REFERENCES users(id) ON DELETE SET NULL,
  review_note         TEXT,
  reviewed_at         TIMESTAMPTZ,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------------------
-- leave_requests（請假申請）
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS leave_requests (
  id            SERIAL PRIMARY KEY,
  user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  leave_type    VARCHAR(20) NOT NULL CHECK (leave_type IN ('事假', '病假', '特別休假', '公假')),
  start_time    TIMESTAMPTZ NOT NULL,
  end_time      TIMESTAMPTZ NOT NULL,
  hours         NUMERIC(5,2) NOT NULL,
  reason        TEXT NOT NULL,
  status        VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  reviewer_id   INTEGER REFERENCES users(id) ON DELETE SET NULL,
  review_note   TEXT,
  reviewed_at   TIMESTAMPTZ,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------------------
-- overtime_requests（加班申請）
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS overtime_requests (
  id            SERIAL PRIMARY KEY,
  user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  start_time    TIMESTAMPTZ NOT NULL,
  end_time      TIMESTAMPTZ NOT NULL,
  hours         NUMERIC(5,2) NOT NULL,
  reason        TEXT NOT NULL,
  status        VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  reviewer_id   INTEGER REFERENCES users(id) ON DELETE SET NULL,
  review_note   TEXT,
  reviewed_at   TIMESTAMPTZ,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------------------
-- rooms
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rooms (
  id             SERIAL PRIMARY KEY,
  name           VARCHAR(100) NOT NULL,
  capacity       INTEGER NOT NULL,
  location_info  VARCHAR(255),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------------------
-- room_bookings
-- ------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS room_bookings (
  id          SERIAL PRIMARY KEY,
  room_id     INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
  user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title       VARCHAR(255) NOT NULL,
  start_time  TIMESTAMPTZ NOT NULL,
  end_time    TIMESTAMPTZ NOT NULL,
  status      VARCHAR(20) NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'cancelled')),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 場地時段排除約束：同一場地的已確認預約不得重疊（決策 3、SPEC.md §4.4）
-- 半開區間 '[)' 使首尾相接不算衝突，與應用層預檢判定式一致
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'no_double_booking'
  ) THEN
    ALTER TABLE room_bookings DROP CONSTRAINT no_double_booking;
  END IF;

  ALTER TABLE room_bookings ADD CONSTRAINT no_double_booking
    EXCLUDE USING gist (
      room_id WITH =,
      tstzrange(start_time, end_time, '[)') WITH &&
    ) WHERE (status = 'confirmed');
END $$;

-- ------------------------------------------------------------------------
-- 索引
-- ------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_attendances_user_date
  ON attendances (user_id, punch_date DESC);

CREATE INDEX IF NOT EXISTS idx_punch_requests_status_user
  ON punch_requests (status, user_id);
CREATE INDEX IF NOT EXISTS idx_punch_requests_reviewer
  ON punch_requests (reviewer_id);

CREATE INDEX IF NOT EXISTS idx_leave_requests_status_user
  ON leave_requests (status, user_id);
CREATE INDEX IF NOT EXISTS idx_leave_requests_reviewer
  ON leave_requests (reviewer_id);

CREATE INDEX IF NOT EXISTS idx_overtime_requests_status_user
  ON overtime_requests (status, user_id);
CREATE INDEX IF NOT EXISTS idx_overtime_requests_reviewer
  ON overtime_requests (reviewer_id);

CREATE INDEX IF NOT EXISTS idx_room_bookings_room_start
  ON room_bookings (room_id, start_time);

-- ------------------------------------------------------------------------
-- updated_at 觸發器（僅掛在含 updated_at 欄位的資料表）
-- ------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_departments_updated_at ON departments;
CREATE TRIGGER trg_departments_updated_at
  BEFORE UPDATE ON departments
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
  BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_system_settings_updated_at ON system_settings;
CREATE TRIGGER trg_system_settings_updated_at
  BEFORE UPDATE ON system_settings
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_attendances_updated_at ON attendances;
CREATE TRIGGER trg_attendances_updated_at
  BEFORE UPDATE ON attendances
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_room_bookings_updated_at ON room_bookings;
CREATE TRIGGER trg_room_bookings_updated_at
  BEFORE UPDATE ON room_bookings
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
