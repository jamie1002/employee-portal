## 1. Monorepo 骨架與環境變數

- [x] 1.1 建立 root `package.json`：`private: true`、`workspaces: ["backend", "frontend"]`、`type: "module"`，並定義 scripts：`dev`、`dev:backend`、`dev:frontend`、`db:migrate`、`db:seed`、`db:reset`、`test`、`test:backend`、`test:frontend`、`test:e2e`、`lint`
- [x] 1.2 建立 `.env.example`，涵蓋：`NODE_ENV`、`PORT`、`APP_TIMEZONE`、`DATABASE_URL`、`TEST_DATABASE_URL`、`JWT_SECRET`、`JWT_EXPIRES_IN`、`CORS_ORIGINS`、`SMTP_HOST`、`SMTP_PORT`、`SMTP_USER`、`SMTP_PASS`、`SMTP_FROM`、`VITE_API_BASE_URL`，每一項附繁體中文說明註解
- [x] 1.3 複製 `.env.example` 為 `.env` 並填入本機值（`DATABASE_URL` 指向 `localhost:5432/employee_portal`、`TEST_DATABASE_URL` 指向 `localhost:5433/employee_portal_test`）
- [x] 1.4 建立 `backend/package.json` 與 `frontend/package.json`，套件版本嚴格採用 `SPEC.md` §2.5 鎖定版本表；**確認 `bcryptjs` 而非 `bcrypt`**
- [x] 1.5 執行 `npm install` 並確認僅在根目錄產生單一 `node_modules` 與 `package-lock.json`

## 2. Docker 環境

- [x] 2.1 建立 `docker-compose.yml` 的 `postgres` 服務：`postgres:16-alpine`、port `5432:5432`、具名 volume `pgdata`、`healthcheck` 使用 `pg_isready`
- [x] 2.2 加入 `postgres_test` 服務：`postgres:16-alpine`、port `5433:5432`、資料庫名 `employee_portal_test`、資料存放使用 `tmpfs`（容器移除即消失）、同樣配置 healthcheck
- [x] 2.3 加入 `pgadmin` 服務：`dpage/pgadmin4`、port `5050:80`、預設帳密由環境變數帶入、`depends_on` 兩個資料庫服務且條件為 `service_healthy`
- [x] 2.4 執行 `docker compose up -d`，確認三個服務皆為 healthy，並以 pgAdmin 成功連上兩個資料庫

## 3. 資料庫 Schema

- [x] 3.1 建立 `db/migrations/001_init.sql` 開頭：`CREATE EXTENSION IF NOT EXISTS btree_gist;` 與共用的 `set_updated_at()` 觸發器函式
- [x] 3.2 建立 `departments`、`users` 兩表：`users.email` UNIQUE、`role` 以 CHECK 限制為 `admin`/`manager`/`employee`、`is_first_login BOOLEAN NOT NULL DEFAULT true`、`department_id` 外鍵 `ON DELETE SET NULL`
- [x] 3.3 建立 `system_settings` 表：`work_start_time TIME`、`work_end_time TIME`、`grace_period_minutes INT`，並以 CHECK 保證僅存在單一設定列（如 `id` 固定為 1）
- [x] 3.4 建立 `attendances` 表：`punch_date DATE`、`punch_in_time`/`punch_out_time` 為 `TIMESTAMPTZ`、`status` CHECK 限 `normal`/`late`/`absent`、`work_hours NUMERIC(5,2)`、**`CONSTRAINT attendances_user_date_unique UNIQUE (user_id, punch_date)`**
- [x] 3.5 建立 `punch_requests`、`leave_requests`、`overtime_requests` 三表：`status` CHECK 限 `pending`/`approved`/`rejected`、含 `reviewer_id`、`review_note`、`reviewed_at`；`punch_requests.type` CHECK 限 `in`/`out`/`both`
- [x] 3.6 建立 `rooms`、`room_bookings` 兩表：`room_bookings.status` CHECK 限 `confirmed`/`cancelled`、時間欄位為 `TIMESTAMPTZ`
- [x] 3.7 加入排除約束：`ALTER TABLE room_bookings ADD CONSTRAINT no_double_booking EXCLUDE USING gist (room_id WITH =, tstzrange(start_time, end_time, '[)') WITH &&) WHERE (status = 'confirmed');`（以 `DROP CONSTRAINT IF EXISTS` 前置確保冪等）
- [x] 3.8 建立索引：`attendances(user_id, punch_date DESC)`、三張申請單表的 `(status, user_id)` 與 `(reviewer_id)`、`room_bookings(room_id, start_time)`
- [x] 3.9 為所有含 `updated_at` 的資料表掛上 `set_updated_at()` 觸發器
- [x] 3.10 確認整份 `001_init.sql` 的每一段 DDL 皆使用 `IF NOT EXISTS` 或等效防護，可重複執行

## 4. 遷移與種子腳本

- [x] 4.1 建立 `db/scripts/migrate.js`：讀取 `db/migrations/` 下的 `.sql` 檔並依檔名排序、逐一在單一連線內執行，輸出繁體中文進度訊息
- [x] 4.2 建立 `db/scripts/seed.js`：以 `bcryptjs` 產生三組展示帳號的雜湊（`Admin123!`、`Manager123!`、`Employee123!`，salt rounds 10）後執行 `db/seed/001_seed.sql`，或直接於腳本內以參數化查詢寫入
- [x] 4.3 撰寫 `db/seed/001_seed.sql`：兩個部門（資訊部、行政部）、三組展示帳號（`is_first_login = true`）、`manager` 與 `employee` 同屬資訊部且該部門 `manager_id` 指向 manager、系統設定（09:00 / 18:00 / 10 分）、四個場地
- [x] 4.4 於種子中加入示範資料：近兩週的出勤紀錄（含至少一筆 `late`）、各狀態的請假／加班／補打卡申請單各數筆、未來三天的會議室預約數筆
- [x] 4.5 建立 `db/scripts/reset.js`：`TRUNCATE ... RESTART IDENTITY CASCADE` 全部業務資料表後重跑 seed；`db:reset` 指向此腳本
- [x] 4.6 執行 `npm run db:migrate` 兩次確認冪等，再執行 `npm run db:seed` 兩次確認資料不重複

## 5. 後端應用骨架

- [x] 5.1 建立 `backend/src/config/env.js`：以 `zod` 定義環境變數 schema 並在模組載入時驗證，缺少 `DATABASE_URL` 或 `JWT_SECRET` 時以繁體中文訊息終止程序
- [x] 5.2 建立 `backend/src/config/db.js`：建立 `pg.Pool`，依 `DATABASE_URL` 是否指向 `localhost`/`127.0.0.1`/`postgres` 決定 `ssl` 為 `false` 或 `{ rejectUnauthorized: false }`；匯出 `query()` 與 `withTransaction()` 兩個 helper
- [x] 5.3 建立 `backend/src/utils/AppError.js`：帶 `statusCode`、`message`、`code` 的自訂錯誤類別
- [x] 5.4 建立 `backend/src/middleware/errorHandler.js`：轉譯 PostgreSQL 錯誤碼 `23505`→409、`23P01`→409、`23503`→400，`AppError` 依其 `statusCode`，其餘→500；500 回應不含堆疊，完整錯誤寫入 pino 日誌
- [x] 5.5 建立 `backend/src/utils/datetime.js`：提供 `getBusinessDate()`（以 `APP_TIMEZONE` 推導營業日）、`toTaipei()`、`formatTime()`；時區預設 `Asia/Taipei`
- [x] 5.6 建立 `backend/src/app.js`：掛載 `helmet`、`cors`（來源讀自 `CORS_ORIGINS`，正式環境禁用 `*`）、`express.json()`、路由、`errorHandler`；**匯出 app 而不呼叫 listen**（供 Supertest 使用）
- [x] 5.7 建立 `backend/src/server.js`：匯入 app 並 `listen(PORT)`
- [x] 5.8 建立 `backend/src/routes/health.routes.js`：`GET /api/health` 執行 `SELECT 1` 探測資料庫，成功回 200（含服務狀態、DB 狀態、伺服器時間），失敗回 503

## 6. 前端骨架

- [x] 6.1 以 Vite 建立 `frontend/`，設定 `vite.config.js` 引入 `@vitejs/plugin-react` 與 **`@tailwindcss/vite`**，並設定 `/api` 代理至後端
- [x] 6.2 建立 `frontend/src/index.css`：`@import "tailwindcss";` + `@theme` 定義深色科技風 token（Slate/Zinc 底板階層、Neon Cyan 強調色、邊框與玻璃效果變數）
- [x] 6.3 **確認專案中不存在 `tailwind.config.js`**（Tailwind v4 會靜默忽略它）
- [x] 6.4 建立 `frontend/src/App.jsx` 與 `main.jsx`：一個套用設計 token 的最小首頁，顯示後端 `/api/health` 的回應以驗證前後端連通
- [x] 6.5 執行 `npm run dev` 確認前端於 5173 啟動、後端於 3000 啟動，且首頁正確顯示健康檢查結果

## 7. 測試基礎建設

- [x] 7.1 建立 `backend/vitest.config.js`：`environment: 'node'`、`setupFiles` 指向測試設定、`fileParallelism: false`（共用同一測試資料庫，避免並行清空互相干擾）
- [x] 7.2 建立 `backend/tests/helpers/db.js`：連線 `TEST_DATABASE_URL`；**在任何清空動作前先檢查資料庫名稱是否以 `_test` 結尾，不符即以繁體中文訊息中止**
- [x] 7.3 於同一 helper 提供 `resetDatabase()`：`TRUNCATE ... RESTART IDENTITY CASCADE` 全部業務表後重新載入種子；提供 `setupTestDb()` 供各測試檔於 `beforeEach` 呼叫
- [x] 7.4 helper 於連線失敗時輸出繁體中文提示，指引先執行 `docker compose up -d`
- [x] 7.5 建立 `frontend/vitest.config.js`（`environment: 'jsdom'`）與 `frontend/src/test/setup.js`（引入 `@testing-library/jest-dom`）
- [x] 7.6 建立 `e2e/playwright.config.js`：`webServer` 同時啟動前後端、`baseURL` 指向前端、失敗時保留 trace 與截圖

## 8. 測試：專案骨架

- [x] 8.1 `backend/tests/health.test.js`：`GET /api/health` 回 200 且含資料庫狀態
- [x] 8.2 健康檢查在資料庫不可用時回 503（以暫時指向錯誤連線字串或 mock pool 錯誤驗證）
- [x] 8.3 `backend/tests/errorHandler.test.js`：以刻意觸發的 `23505`、`23P01`、`23503` 驗證分別轉譯為 409、409、400，且回應不含 SQL 語句
- [x] 8.4 `backend/tests/datetime.test.js`：模擬 UTC 時間為某日 `23:30`，驗證 `getBusinessDate()` 回傳台北時區的**隔日**
- [x] 8.5 環境變數缺漏測試：未設定 `JWT_SECRET` 時 `env.js` 拋出可讀錯誤

## 9. 測試：資料庫 Schema

- [x] 9.1 `backend/tests/schema.test.js`：九張資料表全部存在
- [x] 9.2 時間點欄位型別皆為 `timestamp with time zone`（查詢 `information_schema.columns` 斷言，確保沒有漏網的無時區欄位）
- [x] 9.3 對同一 `(user_id, punch_date)` 插入第二筆 → 拋出 `23505`；不同日期則兩筆皆成功
- [x] 9.4 排除約束：直接插入重疊的 `confirmed` 預約 → 拋出 `23P01`
- [x] 9.5 排除約束邊界：既有 09:00–11:00，插入 11:00–12:00 → **成功**（半開區間）
- [x] 9.6 排除約束條件：既有時段狀態為 `cancelled` 時，插入同時段 `confirmed` → 成功
- [x] 9.7 刪除仍有成員的部門 → 成員保留且 `department_id` 為 `NULL`
- [x] 9.8 更新任一資料列 → `updated_at` 由觸發器自動變更
- [x] 9.9 種子驗證：三組展示帳號存在、`is_first_login` 皆為 `true`、`password_hash` 為 bcrypt 格式、系統設定一筆、場地四筆、manager 與 employee 同部門且部門 `manager_id` 正確

## 10. 測試：測試基礎建設本身

- [x] 10.1 `TEST_DATABASE_URL` 指向非 `_test` 結尾的資料庫時，helper 中止且不執行任何 TRUNCATE
- [x] 10.2 `resetDatabase()` 後插入第一筆資料，其 `id` 為 `1`（驗證 `RESTART IDENTITY`）
- [x] 10.3 確認後端測試程式碼中不存在對 `pg` 模組的 mock
- [x] 10.4 前端 `npm run test:frontend` 可執行一個最小的 RTL 渲染測試
- [x] 10.5 `npm run test:e2e` 可執行一個最小的 Playwright 測試（開啟首頁並斷言標題）

## 11. 驗收

- [x] 11.1 `docker compose up -d` → 三服務 healthy
- [x] 11.2 `npm run db:migrate && npm run db:migrate` → 兩次皆成功（冪等）
- [x] 11.3 `npm run db:reset` → 資料重建成功
- [x] 11.4 `npm run test:backend` → 全綠
- [x] 11.5 `npm run test:frontend` → 全綠
- [x] 11.6 `npm run test:e2e` → 全綠
- [x] 11.7 `npm run dev` → 前端 5173 顯示後端健康檢查結果
- [x] 11.8 以 git 提交本 change 的所有變更
