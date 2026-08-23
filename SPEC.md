# 專案需求規格書：企業員工管理與出勤系統 (Employee Portal)

> **版本**：v1.1（2026-08-23 修訂）
> **v1.1 修訂摘要**：鎖定套件版本、bcrypt → bcryptjs、Auth 定案為 Bearer Token、Tailwind v4 CSS-first、補打卡 UPSERT 補上 `COALESCE`、場地衝突新增 DB 層 `EXCLUDE` 約束、全面改用 `TIMESTAMPTZ` 並定義時區規範、新增測試策略章節（§9）。詳細對照見文末「附錄 A：v1.1 修訂對照表」。

## 1. 專案概述 (Overview)
打造一套具備「簡約科技感 (Modern Minimalist Tech UI)」風格的全端員工管理系統。本專案初期於本地端完成全功能開發與 Docker 驗證，最終目標為將前端託管於 Vercel、後端部署於 Render、資料庫託管於 Neon.tech，作為線上作品集展示與公開互動體驗。

---

## 2. 技術棧與架構 (Tech Stack)

### 2.1. 前端 (Frontend)
React (Vite) + Tailwind CSS + Lucide React + React Router DOM。

* **視覺風格**：簡約科技風（Slate/Zinc 深灰色系底板、電光藍/青色 Neon Cyan 作為強調色、高對比俐落卡片與邊框、微擬態玻璃效果）。
* **⚠️ Tailwind v4 為 CSS-first 設定**：本專案使用 Tailwind CSS v4，**沒有 `tailwind.config.js`**。設定方式為 Vite 引入 `@tailwindcss/vite` plugin，並於主 CSS 檔以 `@import "tailwindcss";` 匯入、以 `@theme { --color-*: ... }` 定義設計 token。任何 v3 時代的 `tailwind.config.js` / `content` 陣列寫法都會**靜默失效**（不報錯但樣式不生效），是本專案最容易浪費時間的陷阱之一。

### 2.2. 後端 (Backend)
Node.js (v24+) + Express 5 (RESTful API, 模組化 Router / Controller / Service 三層架構)。

* **⚠️ Express 5 與 4 的差異**：async handler 內拋出的錯誤會自動傳遞至 error middleware（**不需**安裝 `express-async-errors`）；路由萬用字元語法變更，`app.get('*')` 需改寫為 `app.get('/*splat')`。

### 2.3. 資料庫 (Database)
PostgreSQL 16。
* 本地端：Docker Compose 容器化運行（PostgreSQL + pgAdmin 4 + 獨立測試用 Postgres 實例）。
* 雲端正式環境：Neon.tech (Serverless Postgres，支援 SSL 連線)。

### 2.4. 認證與安全 (Auth & Security)

* **JWT 傳輸方式定案為 Bearer Token**（`Authorization: Bearer <token>`，前端存於 `localStorage`）。
  * **選用理由**：前端部署於 Vercel（`*.vercel.app`）、後端部署於 Render（`*.onrender.com`），兩者為不同 site。若採 HTTP-only Cookie，該 Cookie 屬第三方 Cookie，必須設定 `SameSite=None; Secure` + 前端 `withCredentials` + 後端 CORS `credentials: true`，且在 Safari ITP、Brave 與 Chrome 的第三方 Cookie 封鎖政策下有「訪客直接登不進去」的實際風險；同時 `SameSite=None` 等於放棄 SameSite 的 CSRF 防護，需額外實作 CSRF token。
  * **已知取捨**：`localStorage` 可被 JavaScript 讀取，若站台存在 XSS 漏洞則 token 可能外洩。本專案以 React 預設輸出轉義為基礎防線，並**禁止使用 `dangerouslySetInnerHTML`**。此取捨須寫入 README 的技術決策章節。
* **密碼雜湊使用 `bcryptjs`（非 `bcrypt`）**。
  * **理由**：`bcrypt@6` 為原生 C++ 模組，在 Node 24 + Windows + Alpine 容器三種環境皆存在 prebuilt binary 缺失、退回 `node-gyp` 編譯而失敗的風險。`bcryptjs@3` 為純 JavaScript 實作，API 相容、雜湊格式相同（`$2a$` / `$2b$`），零編譯風險。
  * salt rounds 固定為 `10`。

### 2.5. 鎖定版本 (Locked Versions)

實作時一律採用下列版本，避免版本漂移造成 API 不相容：

| 分類 | 套件與版本 |
| :--- | :--- |
| 後端 | `express@5.2.1`、`pg@8.23.0`、`bcryptjs@3.0.3`、`jsonwebtoken@9.0.3`、`zod@4.4.3`、`cors@2.8.6`、`helmet@8.3.0`、`nodemailer@9.0.5`、`dotenv@17.4.2`、`pino@10.3.1` |
| 前端 | `react@19.2.8`、`react-router-dom@7.18.2`、`vite@8.2.2`、`tailwindcss@4.3.3`、`@tailwindcss/vite@4.3.3`、`lucide-react@1.33.0`、`axios`、`date-fns@4.4.0` |
| 測試 | `vitest@4.1.11`、`supertest@7.2.2`、`@testing-library/react@16.3.2`、`@playwright/test@1.62.1` |

### 2.6. 專案結構 (Monorepo)

```
employee-portal/
├── backend/            # Express API（npm workspace）
├── frontend/           # Vite + React（npm workspace）
├── db/
│   ├── migrations/     # 依序編號的 SQL 遷移腳本
│   └── seed/           # 展示用種子資料
├── e2e/                # Playwright 端到端測試
├── docs/               # 實作計畫與技術決策文件
├── openspec/           # OpenSpec 規格與變更提案
├── docker-compose.yml
└── package.json        # root，npm workspaces + 統一指令入口
```

---

## 3. 角色權限矩陣 (RBAC Matrix)

| 功能模組 | 員工 (Employee) | 主管 (Manager) | 系統管理者 (Admin) |
| :--- | :--- | :--- | :--- |
| **上下班打卡** | 僅限本人打卡與紀錄檢視 | 僅限本人打卡與紀錄檢視 | 僅限本人打卡，可檢視全公司紀錄 |
| **忘記打卡 / 補打卡** | 提出申請、檢視個人進度 | 審核所屬部門同仁申請 | 審核全公司申請、強制覆蓋出勤紀錄 |
| **請假申請** | 提出申請、查看假況與進度 | 審核所屬部門同仁請假 | 審核全體請假、設定假別與配額 |
| **加班申請** | 提出申請、查看個人核可時數 | 審核所屬部門同仁加班 | 審核全體加班、匯出報表 |
| **場地借用** | 預約場地、取消個人預約 | 預約場地、優先預約權限 | 預約、修改、強制釋放所有預約時段 |
| **系統與員工管理** | 無權限 | 檢視部門成員基本資料 | 員工帳號增修刪、部門設定、考勤時間與寬限期設定 |

### 3.1. 權限實作規範

* **`authenticate` middleware**：解析並驗證 `Authorization: Bearer <token>`，將 `{ id, role, department_id }` 掛載於 `req.user`。缺少或無效 token 一律回 **401**。
* **`authorize(...roles)` middleware**：角色不符一律回 **403**。
* **部門範圍檢查**：`manager` 對申請單的審核操作，必須額外驗證「申請人的 `department_id` 等於審核者的 `department_id`」，不符回 **403**。
* **禁止自審**：任何角色（含 admin）皆**不得審核自己送出的申請單**，違反回 **403**。此規則不在原始需求中，但為基本內控要求。
* **最後一位管理者保護**：`PUT /api/users/:id` 若目標使用者目前是 `admin`、變更後角色不再是 `admin`，且系統當下只剩這一位 `admin`，一律回 **400**（`LAST_ADMIN_PROTECTED`），角色不變更。避免管理者（含改自己）被降級後系統零管理者，導致連 `admin` 專屬功能（重置展示資料、改回角色）都無法執行的死局。此規則同樣不在原始需求中，但為基本內控要求。

---

## 4. 核心功能模組規格 (Feature Specifications)

### 4.1. 上下班打卡 (Attendance)
* **上班打卡 (Punch In)**：紀錄當前精準時間。系統比對管理員設定之「表定上班時間」與「遲到寬限時間（分鐘）」，自動判定狀態為 `正常` 或 `遲到`。
  * **判定邊界明確定義**：設 `deadline = work_start_time + grace_period_minutes`。`punch_in_time <= deadline` 判定為 `normal`；`punch_in_time > deadline` 判定為 `late`。（例：09:00 + 10 分 → 09:10:00 為 `normal`，09:10:01 為 `late`。）
* **下班打卡 (Punch Out)**：紀錄下班時間，並自動計算當日實際工時，寫入 `attendances.work_hours`（`NUMERIC(5,2)`，四捨五入至小數點後兩位）。
* **限制與防呆**：
  * 同一天同一使用者不可重複點擊同類型打卡，重複呼叫回 **409 Conflict**（**不得**回 500）。
  * 尚未上班打卡即呼叫下班打卡，回 **400 Bad Request**。
  * 打卡狀態即時反映於首頁儀表板。

### 4.2. 補打卡申請 (Retroactive Punch)
* **申請填寫**：選擇補打卡日期、補打卡類型（`in` 上班卡 / `out` 下班卡 / `both` 上下班同時補）、指定修正時間與申請理由。
* **覆蓋邏輯（關鍵防呆）**：
  * 當補打卡申請經主管/管理員「核准」後，系統必須**直接更新/覆蓋（UPSERT）**該日的出勤紀錄與遲到狀態，不得因主鍵或唯一約束（Unique Constraint）產生 500 資料庫衝突錯誤。
  * **必須使用下列寫法**：
    ```sql
    INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status)
    VALUES ($1, $2, $3, $4, $5)
    ON CONFLICT (user_id, punch_date)
    DO UPDATE SET
      punch_in_time  = COALESCE(EXCLUDED.punch_in_time,  attendances.punch_in_time),
      punch_out_time = COALESCE(EXCLUDED.punch_out_time, attendances.punch_out_time),
      status         = EXCLUDED.status,
      work_hours     = EXCLUDED.work_hours,
      updated_at     = now();
    ```
  * **`COALESCE` 為必要而非可選**：`type = 'in'` 的補單僅帶上班時間，`punch_out_time` 為 `NULL`。若直接寫 `SET punch_out_time = EXCLUDED.punch_out_time`，會把該日原本已存在的下班時間清成 `NULL`，造成**靜默的資料遺失**（API 回 200，資料卻壞了，比 500 更難察覺）。
  * **交易邊界**：「更新申請單狀態」與「UPSERT 出勤紀錄」兩個動作必須包在**同一個 transaction** 內，任一失敗則全部回滾。

### 4.3. 請假與加班審核模組 (Leave & Overtime)
* **請假申請**：支援事假、病假、特別休假、公假。具備「開始時間」與「結束時間」，自動扣除週末並計算請假總時數。
  * **時數計算演算法**：將請假區間依日切分，僅計入週一至週五；每個工作日僅計算該日 `work_start_time` ~ `work_end_time` 與請假區間的**交集長度**。禁止使用「總時數 ÷ 24 × 8」這類近似算法。
* **加班申請**：填寫加班起始與結束時段、加班事由，時數為區間長度（不扣週末）。
* **審核工作流**：主管/管理員進入審核面板，可執行「核准」或「駁回」，並填寫駁回備註；申請單狀態包含 `待審核 (pending)`、`已核准 (approved)`、`已駁回 (rejected)`。
  * **狀態機**：僅允許 `pending → approved` 或 `pending → rejected`。對已審核的單再次審核，回 **409 Conflict**。

### 4.4. 場地預約模組 (Venue Booking)
* **指定場地清單**：
  1. `大會議室 (Large Conference Room)`：容納 20 人，附投影與視訊設備。
  2. `小會議室 1 (Small Meeting Room 1)`：容納 6 人。
  3. `小會議室 2 (Small Meeting Room 2)`：容納 6 人。
  4. `交誼廳 (Lounge Area)`：開放空間，活動或放鬆交流。

* **時段衝突阻擋演算法（Double-Booking Prevention）— 雙層防護**

  **第一層｜應用層預檢（負責回覆友善訊息）**
  ```sql
  SELECT b.*, u.name AS booked_by
  FROM room_bookings b JOIN users u ON u.id = b.user_id
  WHERE b.room_id = :target_room_id
    AND b.status = 'confirmed'
    AND b.start_time < :new_end_time
    AND b.end_time   > :new_start_time;
  ```
  若有結果，回 **409 Conflict** 並明確提示衝突時間與預約人姓名。
  （此判定式天然允許「首尾相接」：09:00–11:00 與 11:00–12:00 **不算**衝突，必須放行。）

  **第二層｜資料庫層排除約束（負責正確性保證）**
  ```sql
  CREATE EXTENSION IF NOT EXISTS btree_gist;

  ALTER TABLE room_bookings ADD CONSTRAINT no_double_booking
    EXCLUDE USING gist (
      room_id WITH =,
      tstzrange(start_time, end_time, '[)') WITH &&
    ) WHERE (status = 'confirmed');
  ```

  * **為何第一層不夠**：單靠 SELECT 預檢是典型的 **check-then-act (TOCTOU) 競態**。兩個並行請求可能同時 SELECT 到「無衝突」，接著兩者都成功 INSERT，double booking 依然發生。Render 上多 instance 或單 instance 高併發時，這都不是理論問題。唯有資料庫層的約束能在所有並行路徑下保證不變條件。
  * **`'[)'` 半開區間**是刻意選擇：它讓「前一場 10:00 結束、後一場 10:00 開始」不算重疊，與第一層應用層的判定式行為完全一致，避免兩層規則打架。
  * **錯誤轉譯**：攔截 PostgreSQL 排除約束違反錯誤碼 `23P01`，同樣轉為 **409**，不得外洩成 500。

* **視覺化呈現**：提供「甘特圖 / 時間軸」或「日曆視圖」，以顏色方塊直觀標示已被佔用的時段。

---

## 5. 資料庫模型設計 (PostgreSQL Schema)

* **`departments`**：`id`, `name`, `manager_id`, `created_at`, `updated_at`
* **`users`**：`id`, `name`, `email` (UNIQUE), `password_hash`, `role` (admin / manager / employee), `department_id`, `is_first_login` (BOOLEAN, default true), `created_at`, `updated_at`
* **`system_settings`**：`id`, `work_start_time` (TIME, e.g. "09:00"), `work_end_time` (TIME, e.g. "18:00"), `grace_period_minutes` (INT, e.g. 10), `updated_at`
* **`attendances`**：`id`, `user_id`, `punch_date` (DATE), `punch_in_time`, `punch_out_time`, `status` (normal / late / absent), `work_hours` (NUMERIC(5,2)), `created_at`, `updated_at`, **CONSTRAINT: UNIQUE(user_id, punch_date)**
* **`punch_requests`**：`id`, `user_id`, `target_date` (DATE), `type` (in/out/both), `requested_in_time`, `requested_out_time`, `reason`, `status`, `reviewer_id`, `review_note`, `reviewed_at`, `created_at`
* **`leave_requests`**：`id`, `user_id`, `leave_type`, `start_time`, `end_time`, `hours`, `reason`, `status`, `reviewer_id`, `review_note`, `reviewed_at`, `created_at`
* **`overtime_requests`**：`id`, `user_id`, `start_time`, `end_time`, `hours`, `reason`, `status`, `reviewer_id`, `review_note`, `reviewed_at`, `created_at`
* **`rooms`**：`id`, `name`, `capacity`, `location_info`, `created_at`
* **`room_bookings`**：`id`, `room_id`, `user_id`, `title`, `start_time`, `end_time`, `status` (confirmed / cancelled), `created_at`, `updated_at`

### 5.1. 型別與時區規範（重要）

* 所有「時間點」欄位一律使用 **`TIMESTAMPTZ`**（儲存 UTC），禁用無時區的 `TIMESTAMP`。
* `system_settings.work_start_time` / `work_end_time` 使用 **`TIME`**（表定時間，與日期無關）。
* `attendances.punch_date` 與 `punch_requests.target_date` 使用 **`DATE`**。
* **`punch_date` 的取值必須以台北時區推導**：
  ```sql
  (now() AT TIME ZONE 'Asia/Taipei')::date
  ```
  **不可**直接使用 UTC 日期。台灣時間 08:00 對應 UTC 前一日 00:00，若用 UTC 日期會把早班打卡記到前一天，且此錯誤會沿著 `UNIQUE(user_id, punch_date)` 一路污染補打卡的 UPSERT 目標列，屬於難以察覺的連鎖錯誤。
* 應用時區以環境變數 `APP_TIMEZONE`（預設 `Asia/Taipei`）集中管理，禁止在程式碼中散落硬編碼時區字串。

### 5.2. 索引與約束補強

* `CREATE EXTENSION IF NOT EXISTS btree_gist;`（供 §4.4 排除約束使用）
* `attendances`：`UNIQUE(user_id, punch_date)`、索引 `(user_id, punch_date DESC)`
* `punch_requests` / `leave_requests` / `overtime_requests`：索引 `(status, user_id)`、`(reviewer_id)`
* `room_bookings`：索引 `(room_id, start_time)`、排除約束 `no_double_booking`
* `users.department_id` → `departments.id`：`ON DELETE SET NULL`
* 所有含 `updated_at` 的資料表建立共用觸發器自動更新該欄位。

---

## 6. 避坑清單與關鍵實作規範 (Anti-Pitfall Guidelines)

1. **首次登入密碼修改機制**：
   * 預設建立的測試帳號 `is_first_login = true`。
   * 登入後若偵測到首次登入，前端強制導向修改密碼頁面；後端更新密碼 API 必須正確更新 `password_hash` 並將 `is_first_login` 設為 `false`，嚴禁因欄位型態或認證判定失敗導致更新卡死。
   * **實作規範**：`password_hash` 與 `is_first_login = false` 必須在**同一個 UPDATE 語句**內完成，並以 `RETURNING` 確認 `rowCount === 1`。首次登入狀態的唯一真實來源是資料庫的 `is_first_login` 欄位，前端不得自行快取或推論。
2. **Docker 與雲端環境變數相容性**：
   * 資料庫連線一律透過 `DATABASE_URL` 或解析後的環境變數。
   * 本地 Docker 內部連線主機名稱使用 `postgres`（非 `localhost`）。
   * 連線至 Neon.tech 雲端資料庫時，連線設定必須自動支援 SSL：`ssl: { rejectUnauthorized: false }`。判斷依據為連線字串是否指向本機（`localhost` / `127.0.0.1` / `postgres`），是則關閉 SSL，否則啟用。
3. **CORS 與生產環境路徑**：
   * 後端需配置 `cors` middleware，支援來自 Vercel 前端網域及本地 `http://localhost:5173`。
   * 允許來源以環境變數 `CORS_ORIGINS`（逗號分隔）設定，正式環境**禁止**使用 `*`。
4. **SMTP 郵件發送容錯機制**：
   * 建立使用者發送通知信時，若環境變數未填寫 SMTP 帳密，系統應以 `console.log` 模擬發信並正常完成帳號建立，不得中斷 API 請求。
   * 即使 SMTP 已設定但發送失敗（逾時、認證錯誤），亦僅記錄錯誤日誌，**不得**讓建立帳號的 API 回傳失敗。
5. **時區處理規範（新增）**：
   * 見 §5.1。核心原則：**存 UTC、算用台北、顯示用台北**。
   * 後端所有「今天是哪一天」的判斷一律經 `AT TIME ZONE 'Asia/Taipei'`。
   * 前端顯示統一透過 `date-fns` 格式化，不得依賴瀏覽器預設時區的隱含行為。
6. **測試資料庫隔離策略（新增）**：
   * `docker-compose.yml` 除正式開發用 Postgres（port `5432`）外，另起一個獨立的測試用 Postgres（port `5433`，資料庫名 `employee_portal_test`），避免測試把開發資料清空。
   * 後端整合測試於每個測試檔的 `beforeEach` 執行 `TRUNCATE ... RESTART IDENTITY CASCADE` 後重跑 seed，確保測試間零污染、可任意順序執行。
   * CI 環境改用 GitHub Actions 的 `services: postgres`，但共用同一套 migration / seed / truncate helper，不另寫一份。

---

## 7. 作品集特化功能 (Portfolio & Demo Optimizations)

為方便面試官與訪客無阻礙體驗，需實作以下專用設計：

1. **登入頁「一鍵代入測試帳號」按鈕**：
   * `[👑 管理者 Admin]` (帳號: `admin@demo.com` / 密碼: `Admin123!`)
   * `[👔 部門主管 Manager]` (帳號: `manager@demo.com` / 密碼: `Manager123!`)
   * `[💻 一般員工 Employee]` (帳號: `employee@demo.com` / 密碼: `Employee123!`)
   * 點擊按鈕自動填入帳密並執行登入。
   * **這三組帳密固定不變**：種子資料的 `is_first_login` 即為 `false`，一鍵代入登入後
     直接進入儀表板，不強制走改密碼流程；後端服務層（`DEMO_ACCOUNT_EMAILS`）鎖死這
     三組帳號的密碼變更請求一律回 403，避免任何訪客的操作讓後面的訪客無法用文件上的
     帳密登入。首次登入強制改密碼功能改由「登入後建立一個新員工帳號」體驗（新帳號預設
     `is_first_login = true`，不受此鎖定限制）。
2. **冷啟動喚醒提示 (Cold-Start Banner)**：
   * 前端封裝 Axios / Fetch 攔截器，若後端 API 超過 3 秒未回應（Render 免費伺服器休眠喚醒中），自動在畫面頂部浮現帶有進度動畫的科技感橫幅：
     > *「系統正在喚醒雲端伺服器（預計需 20~30 秒），請稍候...」*
   * 請求完成（成功或失敗）後橫幅須自動消失；多個並行請求僅顯示一個橫幅。
3. **一鍵重置展示資料 API (`POST /api/demo/reset`)**：
   * 管理者後台提供「重置示範資料」按鈕，點擊後自動清理髒資料並重新載入完整的預設考勤、請假與會議室時段假資料。
   * 僅 `admin` 可呼叫（其餘回 403）；於單一 transaction 內執行 `TRUNCATE ... RESTART IDENTITY CASCADE` 後重跑 seed；回傳各資料表筆數摘要。
   * 重置後三組展示帳號的 `is_first_login` 固定為 `false`（密碼本就不可變更，見上）。
   * 正式環境另有背景排程：連續閒置超過 `DEMO_RESET_IDLE_MINUTES`（預設 15）分鐘即自動
     觸發同一套重置邏輯，不需要等訪客手動點擊；採「閒置才重置」避免打斷正在操作中的
     訪客（見 `backend/src/jobs/demoAutoReset.js`）。

---

## 8. 開發實作階段 (Execution Roadmap)

本專案以 OpenSpec 管理，Roadmap 對應為 6 個依序執行的 change：

| # | OpenSpec Change | 對應原 Phase | 完成判準 |
| :-- | :--- | :--- | :--- |
| 1 | `bootstrap-foundation` | Phase 1 | `docker compose up -d` 可啟動；migration 冪等；seed 後三組帳號存在；`GET /api/health` 回 200 |
| 2 | `auth-and-rbac` | Phase 2/3 | 登入、`/me`、改密碼整合測試全綠；E2E 首登改密碼流程通過 |
| 3 | `attendance-punch` | Phase 2/3 | 遲到邊界三點測試通過；重複打卡回 409 |
| 4 | `requests-workflow` | Phase 2/3 | 補打卡 UPSERT 雙情境皆 200 且無資料遺失；審核狀態機與部門權限測試全綠 |
| 5 | `venue-booking` | Phase 2/3 | 六種重疊拓撲測試全綠（含首尾相接須放行）；併發測試恰好一筆成功 |
| 6 | `demo-and-deploy` | Phase 4/5 | demo reset、SMTP 容錯測試通過；三大 E2E 驗收全綠；CI 全綠 |

---

## 9. 測試策略 (Testing Strategy)

### 9.1. 三層測試
| 層級 | 工具 | 範圍 |
| :--- | :--- | :--- |
| 後端整合 | Vitest + Supertest + 真實 Postgres | API 契約、RBAC、SQL 正確性、錯誤碼。**本專案的主力防線** |
| 前端元件 | Vitest + React Testing Library | 表單驗證、冷啟動橫幅、時間軸衝突渲染、一鍵登入按鈕 |
| 端到端 | Playwright | §9.2 三大驗收情境，跨模組真實流程 |

**不使用 mock 資料庫**：後端測試一律打真實 Postgres。本專案的風險集中在 SQL 行為本身（UNIQUE 衝突、UPSERT 覆蓋語意、排除約束、時區轉換），mock 掉資料庫等於把要測的東西測掉了。

### 9.2. 端到端驗收情境（原 Phase 4，須由 Playwright 自動化）
1. **首次登入改密碼**：以 admin 建立的一個全新員工帳號登入（展示帳號固定 `is_first_login=false` 且密碼不可變更，不適用此情境）→ 被強制導向改密碼頁 → 完成修改 → 進入 Dashboard → 登出 → 可用新密碼再次登入。
2. **補打卡覆蓋**：員工對「已有出勤紀錄的日期」送出補打卡 → 主管核准 → 員工端出勤紀錄已被覆蓋、狀態更新，且**全程無 500**。
3. **會議室重疊防擋**：於時間軸建立一筆預約 → 再送出重疊時段 → 收到 409 並顯示衝突時段與預約人姓名。

### 9.3. 必測邊界清單
* **遲到判定**：09:00 + 寬限 10 分 → `08:59:00` 為 `normal`、`09:10:00` 為 `normal`、`09:10:01` 為 `late`。
* **場地重疊六種拓撲**（既有 09:00–11:00）：完全相同 / 被包含 / 包含既有 / 前緣搭到 / 後緣搭到 → 皆 **409**；**首尾相接（11:00–12:00）→ 201 必須放行**。
* **併發預約**：`Promise.all` 同時送出兩筆相同時段 → 恰好一筆 201、一筆 409。
* **補打卡 `type='in'`**：核准後該日原有的 `punch_out_time` 必須保留（驗證 `COALESCE`）。
* **請假時數**：跨週末的申請（週五 ~ 週一）須正確排除週六、週日。
* **權限**：employee 打 admin 端點 403；manager 審跨部門單 403；任何人審自己的單 403。
* **登入安全**：帳號不存在與密碼錯誤須回傳**相同**的 401 訊息，不得洩漏帳號是否存在。

### 9.4. CI (GitHub Actions)
push / PR 觸發：`services: postgres:16` → migration + seed → 後端 Vitest → 前端 Vitest → build → Playwright。失敗時以 `actions/upload-artifact` 上傳 Playwright 的截圖與 trace。

---

## 附錄 A：v1.1 修訂對照表

| 節次 | v1.0 原內容 | v1.1 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| §2.4 | 「JWT + HTTP-only Cookie / Bearer Token」 | 定案為 **Bearer Token** 並附取捨理由 | 原文二擇一未定案，實作時會反覆搖擺；跨網域下 Cookie 方案有訪客登不進去的實際風險 |
| §2.4 | 密碼使用 `bcrypt` | 改用 **`bcryptjs`** | `bcrypt@6` 原生模組在 Node 24 / Windows / Alpine 皆有編譯失敗風險 |
| §2.1 | 未指明 Tailwind 版本 | 註明 **v4 CSS-first**，無設定檔 | v3 寫法會靜默失效，最耗時的陷阱 |
| §2.2 | 「Node.js + Express」 | 註明 **Express 5** 的兩項行為差異 | 路由萬用字元語法變更會直接讓路由失效 |
| §2.5 | 無 | 新增**鎖定版本表** | 避免實作時版本漂移 |
| §4.1 | 「自動判定正常或遲到」 | 明確定義 `<=` / `>` 邊界 | 邊界最容易寫成 `>=` 而錯 |
| §4.2 | UPSERT 僅要求不得 500 | 補上 **`COALESCE`** 完整寫法與交易邊界 | 原寫法會讓 `type='in'` 補單把下班時間清成 NULL，屬靜默資料遺失，比 500 更難察覺 |
| §4.3 | 「自動扣除週末並計算時數」 | 明確定義逐日交集演算法 | 避免用 ÷24×8 的近似算法 |
| §4.4 | 僅有 SELECT 預檢 | 新增 **DB 層 `EXCLUDE USING gist` 約束** | SELECT 預檢是 check-then-act 競態，並行下仍會 double booking |
| §5 | 欄位型別未指定 | 全面 **`TIMESTAMPTZ`**，補 `work_hours`、`review_note`、`updated_at` | 型別不明會造成時區與精度混亂 |
| §5.1 | 無 | 新增**時區規範**，`punch_date` 須 `AT TIME ZONE 'Asia/Taipei'` | UTC 日期會讓早班打卡記到前一天並污染 UPSERT |
| §5.2 | 無 | 新增**索引與約束補強** | 查詢效能與參照完整性 |
| §6 | 4 點 | 新增第 **5 點時區處理**、第 **6 點測試 DB 隔離** | 兩者皆為會反覆咬人的坑，值得升格為規範 |
| §3.1 | 無 | 新增**權限實作規範**（含禁止自審） | 原矩陣未涵蓋自審漏洞 |
| §8 | Phase 1~5 | 對應到 **6 個 OpenSpec change** 並補完成判準 | 讓 Roadmap 與實際執行單位一致 |
| §9 | 無 | 新增**測試策略**章節 | 原規格完全未提測試 |
