# database-schema

## Purpose

定義員工入口網站的 PostgreSQL 資料庫結構，涵蓋 SPEC.md §5 所列的全部 9 張資料表、其欄位型別、約束與索引，並提供可重複執行的遷移與種子腳本，確保資料完整性由資料庫層保證而非僅依賴應用層檢查。

## Requirements

### Requirement: 資料表定義完整涵蓋需求規格

資料庫 SHALL 包含 `SPEC.md` §5 所列的全部 9 張資料表，欄位、型別與參照關係與規格一致。

#### Scenario: 建立全部資料表

- **WHEN** 執行 `npm run db:migrate` 於空白資料庫
- **THEN** `departments`、`users`、`system_settings`、`attendances`、`punch_requests`、`leave_requests`、`overtime_requests`、`rooms`、`room_bookings` 九張資料表全部建立成功

#### Scenario: 角色與狀態值受限

- **WHEN** 嘗試寫入 `users.role` 為 `admin` / `manager` / `employee` 以外的值
- **THEN** 資料庫拒絕寫入（CHECK 約束或 ENUM 型別），其他狀態欄位（申請單 `status`、出勤 `status`、預約 `status`）亦同

### Requirement: 遷移腳本冪等且可重複執行

遷移腳本 SHALL 可重複執行而不失敗，使開發者與 CI 不需先手動清空資料庫。

#### Scenario: 重複執行遷移

- **WHEN** 連續執行 `npm run db:migrate` 兩次
- **THEN** 第二次執行成功結束且不拋出錯誤（所有 DDL 皆使用 `IF NOT EXISTS` 或等效防護）

### Requirement: 時間欄位型別與時區規範

所有時間點欄位 SHALL 使用 `TIMESTAMPTZ` 儲存 UTC，表定時間使用 `TIME`，營業日使用 `DATE`，避免時區語意混淆。

#### Scenario: 時間點欄位型別

- **WHEN** 檢查 `attendances.punch_in_time`、`punch_out_time`、各申請單的 `start_time` / `end_time`、`room_bookings.start_time` / `end_time` 的型別
- **THEN** 全部為 `timestamp with time zone`，專案中不存在任何無時區的 `timestamp` 欄位

#### Scenario: 表定時間與營業日欄位型別

- **WHEN** 檢查 `system_settings.work_start_time` / `work_end_time` 與 `attendances.punch_date`、`punch_requests.target_date`
- **THEN** 前者為 `time`，後者為 `date`

### Requirement: 出勤紀錄唯一約束

每位使用者每個營業日 SHALL 僅能有一筆出勤紀錄，此約束是補打卡覆蓋邏輯（UPSERT）的前提。

#### Scenario: 重複插入同一天的出勤紀錄

- **WHEN** 對同一 `user_id` 與同一 `punch_date` 插入第二筆出勤紀錄
- **THEN** 資料庫拋出錯誤碼 `23505`

#### Scenario: 不同日期可各有紀錄

- **WHEN** 對同一 `user_id` 插入兩筆不同 `punch_date` 的出勤紀錄
- **THEN** 兩筆皆成功寫入

### Requirement: 場地預約排除約束

資料庫 SHALL 以排除約束保證同一場地的已確認預約時段不重疊，使並行請求下的正確性由資料庫層保證，而非僅依賴應用層預檢。

#### Scenario: 啟用 btree_gist 擴充

- **WHEN** 執行遷移
- **THEN** `btree_gist` 擴充已安裝，`room_bookings` 上存在排除約束 `no_double_booking`

#### Scenario: 直接插入重疊的已確認預約

- **WHEN** 繞過應用層，直接對資料庫插入與既有 `confirmed` 預約時段重疊、且同一 `room_id` 的第二筆 `confirmed` 預約
- **THEN** 資料庫拋出錯誤碼 `23P01`

#### Scenario: 首尾相接不算重疊

- **WHEN** 既有預約為 09:00–11:00，插入同場地 11:00–12:00 的 `confirmed` 預約
- **THEN** 插入成功（排除約束使用半開區間 `'[)'`）

#### Scenario: 已取消的預約不佔用時段

- **WHEN** 既有預約時段為 09:00–11:00 但 `status = 'cancelled'`，插入同場地同時段的 `confirmed` 預約
- **THEN** 插入成功（排除約束帶有 `WHERE (status = 'confirmed')` 條件）

### Requirement: 索引、參照完整性與更新時間戳

資料庫 SHALL 為高頻查詢建立索引、定義明確的參照刪除行為，並自動維護 `updated_at`。

#### Scenario: 高頻查詢索引存在

- **WHEN** 檢查索引清單
- **THEN** `attendances(user_id, punch_date)`、三張申請單資料表的 `(status, user_id)`、`room_bookings(room_id, start_time)` 皆存在對應索引

#### Scenario: 刪除部門後使用者不被連帶刪除

- **WHEN** 刪除一個仍有成員的部門
- **THEN** 該部門成員的 `department_id` 被設為 `NULL`，使用者本身保留

#### Scenario: 更新時間戳自動維護

- **WHEN** 更新任一含 `updated_at` 欄位的資料列
- **THEN** `updated_at` 由資料庫觸發器自動更新為當前時間，不需應用層指定

### Requirement: 展示用種子資料

種子腳本 SHALL 建立可直接展示的完整資料，包含三組角色帳號、部門、系統設定、四個場地與各模組的示範紀錄。

#### Scenario: 三組展示帳號建立

- **WHEN** 執行 `npm run db:seed`
- **THEN** `admin@demo.com`、`manager@demo.com`、`employee@demo.com` 三個帳號存在，角色分別為 `admin` / `manager` / `employee`，且 `is_first_login` 皆為 `true`

#### Scenario: 密碼以 bcryptjs 雜湊

- **WHEN** 檢視任一展示帳號的 `password_hash`
- **THEN** 其為 bcrypt 格式雜湊值（`$2a$` 或 `$2b$` 開頭），而非明文

#### Scenario: 系統設定與場地清單

- **WHEN** 種子執行完成
- **THEN** `system_settings` 有一筆紀錄（`09:00` / `18:00` / 寬限 10 分鐘），`rooms` 有四筆：大會議室（20 人）、小會議室 1（6 人）、小會議室 2（6 人）、交誼廳

#### Scenario: 部門與主管關聯正確

- **WHEN** 種子執行完成
- **THEN** `manager@demo.com` 與 `employee@demo.com` 屬於同一部門，且該部門的 `manager_id` 指向 `manager@demo.com`

#### Scenario: 種子腳本可重複執行

- **WHEN** 連續執行 `npm run db:seed` 兩次
- **THEN** 第二次執行成功且資料不重複（先清空再寫入，或使用 `ON CONFLICT DO NOTHING`）
