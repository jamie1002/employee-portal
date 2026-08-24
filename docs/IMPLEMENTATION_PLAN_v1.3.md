# Employee Portal v1.3 — 後端轉譯（Express → FastAPI）+ 22 項修訂 實作計畫

> 規劃者：Opus 5｜規劃日期：2026-08-24｜執行者：Sonnet（依本檔逐批執行）
> 本檔為 v1.3 的專案內正本。上一輪規劃見 `docs/IMPLEMENTATION_PLAN.md`（v1.0–v1.2）。

---

## 0. Phase 0 偵查結論

### 0.1 admin 是否有「繞過申請單、直接覆蓋 attendances」的功能？

**沒有。** 全專案唯三會寫入 `attendances` 的路徑：

| 路徑 | 檔案 | 觸發者 |
|---|---|---|
| 上/下班打卡 | `backend/src/services/attendance.service.js`（`punchIn` / `punchOut`）→ `upsertAttendance({merge:false})` | 使用者本人 |
| 補打卡核准 | `backend/src/services/punchRequest.service.js`（`onApprove`）→ `upsertAttendance({merge:true})` | 審核者，且必經 `punch_requests` |
| 曠職自動標記 | `backend/src/jobs/absentAutoMark.js`（單一 `INSERT ... ON CONFLICT DO NOTHING`） | 排程，非人為 |

`backend/src/routes/attendance.routes.js` 只有 4 個 GET/POST，**沒有 `PUT/PATCH/DELETE /api/attendances/:id`**；
`GET /api/attendance`（admin-only）純唯讀。`backend/src/repositories/attendance.repository.js` 也只匯出
`findByUserAndDate / findByUser / countByUser / findAll / upsertAttendance`，沒有任意欄位更新函式。

> **推論**：目前沒有、且 v1.3 也不打算新增 admin 直接覆蓋功能（第 18 項需求本身就是「唯讀展示異動」）。

### 0.2 「瀏覽器跳出記住密碼提示」的成因

**原需求假設（缺少 `autocomplete`）不成立。** `frontend/src/pages/LoginPage.jsx` 已經明確標了
`autoComplete="username"` 與 `autoComplete="current-password"`，兩個 input 都由 React state 受控
（`onChange` 正常更新），一鍵代入按鈕 `handleQuickLogin()` 走的也是 `setEmail()/setPassword()`
而非直接改 DOM value。**沒有任何 DOM 直改行為。**

真正的觸發點是 Chrome/Edge 密碼管理員的兩條啟發式規則，兩條在現況下都會命中：

1. **表單送出**：手動填帳密 → `<form onSubmit>` → 導頁。這是標準登入表單，瀏覽器提示儲存屬**正確行為**。
2. **JS 登入偵測**：`handleQuickLogin()` 把真實密碼 `setPassword()` 寫進 `type="password"` 欄位，
   接著 `navigate()` 讓整個表單從 DOM 卸載。Chrome 把「密碼欄有值 → 表單消失 → 未回到登入頁」
   判定為「JS 登入成功」，同樣彈出儲存提示。**這條是展示情境下真正惱人的那一個** —— 訪客九成走一鍵代入。

**修法（第 14 項）**：

- **一鍵代入路徑**：`handleQuickLogin()` **不再寫入兩個 input**，改為直接
  `performLogin(account.email, account.password)`。密碼字串從此不曾進入 `type="password"` 欄位，
  規則 2 無從命中。（副作用：畫面上不再看到帳密被「填進去」——改在按鈕下方以純文字
  `<p>` 顯示該帳號的 email 作為視覺回饋，純文字不會被密碼管理員辨識。）
- **手動表單路徑**：`autocomplete` 屬性**維持不動**（`username` / `current-password` 是正確的語意，
  改成 `off` / `new-password` 只會讓自動填入壞掉、對儲存提示卻幾乎無效）。手動登入時瀏覽器提示儲存
  是它該做的事，**接受並寫進 README「已知範圍限制」**。
- 額外加上 `data-1p-ignore` / `data-lpignore="true"`（1Password / LastPass 專用的忽略提示屬性），
  對 Chrome 原生管理員無效但能少一層第三方擴充的干擾，成本為零。

### 0.3 §4.3 請假時數為什麼會把 9 小時全算進去

**檔案**：`backend/src/services/leaveHours.service.js`，函式 **`calculateLeaveHours()`**。

現況（第 40–58 行）逐日切分後，每個工作日只做一次交集：

```js
const dayWorkStart = zonedTimeToUtc(y, m, d, workStart.hour, workStart.minute, tz);  // 09:00
const dayWorkEnd   = zonedTimeToUtc(y, m, d, workEnd.hour,   workEnd.minute,   tz);  // 18:00
const lo = start > dayWorkStart ? start : dayWorkStart;
const hi = end   < dayWorkEnd   ? end   : dayWorkEnd;
if (hi - lo > 0) totalMs += hi - lo;   // ← 09:00–18:00 整段 9 小時，午休未扣
```

**成因**：交集區間直接取 `[work_start, work_end]` 這一個連續區間，中間的 12:00–13:00 午休
沒有被切開。請整天假 09:00–18:00 → `hi - lo = 9h`，但同一天正常上班的
`attendances.work_hours` 只會是 8h（`attendance.service.js` 的 `dailyTargetMs()` 明確
`- LUNCH_BREAK_MS`）。**兩套演算法對「一天等於幾小時」的答案不一致**，這才是 bug 本體。

佐證：`db/seed/001_seed.sql` 第 137 行的示範請假單 09:00–18:00 硬寫 `hours = 9`，
`backend/tests/leaveRequest.hours.test.js` 也是照 9 小時斷言的 —— 修完第 11 項時這兩處**必須同步改成 8**。

### 0.4 §4.2 的 UPSERT 覆蓋邏輯有沒有套用在請假核准上？

**完全沒有。** `backend/src/controllers/leaveRequest.controller.js` 的 `review()` 呼叫
`requestReviewService.reviewRequest({...})` 時**沒有傳 `onApprove`**（對照
`punchRequest.controller.js` 有傳 `punchRequestService.onApprove`），且
`leaveRequest.service.js` 根本沒有匯出 `onApprove`。

`requestReview.service.js` 的設計本身是對的 —— 它把 `onApprove(client, request)` 做成
可選回呼、整段包在 `withTransaction` 內，註解也寫明「目前僅補打卡有」。所以第 12 項
**不需要改狀態機，只需要補一個 `leave_request.service.on_approve()` 並在 router 掛上去**。

現況後果：請假核准後 `attendances` 沒有任何紀錄 → 該日仍是空白；
更糟的是 `absentAutoMark` 雖然會排除「已核准請假涵蓋整天」的日子（`NOT EXISTS` 子查詢），
但那只是「不標曠職」，出勤表上依然是一片空的，使用者看不出自己那天請了假。

---

## 1. 兩個方案決策（寫進 README 技術決策章節）

### 決策 A：第 18 項採 **方案一（join 查詢，不新增稽核表）**

**依據**：0.1 確認沒有、也不會有繞過申請單的直接覆蓋路徑。`attendances` 的每一次異動都能從
`punch_requests` / `leave_requests` 以 `(user_id, 日期)` 完整回推，稽核表會是**衍生資料的重複儲存** ——
多一張表就多一條「寫入路徑漏寫 audit log」的失敗模式，而它能提供的資訊 join 查詢已全部涵蓋。

**實作**：新增 `GET /api/attendance/changes?user_id=&start_date=&end_date=`，一支 SQL 把兩張申請表
`UNION ALL` 成統一形狀（`source`、`request_id`、`status`、`submitted_at`、`reviewer_name`、
`reviewed_at`、`review_note`、`detail`），依 `(user_id, date)` 分組回傳；前端「顯示異動」勾選欄
與月度匯出共用同一支 API，不做 N+1 逐列查詢。

**未來若真的加了 admin 直接覆蓋**：README 明確註記「屆時必須改採 `attendance_audit_log` 方案，
因為直接覆蓋的『前後值』無法從任何申請表回推」。

### 決策 B：第 21 項匯出格式採 **`.xlsx`（openpyxl）**，不做 PDF

**依據**：PDF 橫式在這個專案有一個實際會炸的點 —— **中文字型**。ReportLab / WeasyPrint / fpdf2 都不內建
CJK 字型，Render 的 Python 容器也沒有預裝 Noto Sans TC，結果就是整份報表變成豆腐方塊。要修得把
一個 10MB+ 的 TTF 塞進 repo 並在部署容器註冊，為了一個 demo 的匯出功能不划算。
`openpyxl` 對中文零字型相依，且「使用者自選欄位」在試算表裡是原生語意（欄就是欄），
轉成 PDF 反而要自己處理欄寬與換頁。

**實作**：畫面上先以 HTML 表格即時預覽（同一份 JSON 資料來源），確認後按「下載 .xlsx」。
README 註明「demo 僅開放單一匯出格式」與上述理由。

---

## 2. Part 1：後端轉譯藍圖

### 2.1 目錄結構（`backend/` 路徑保留，讓 `render.yaml` 的 `rootDir` 不用大改）

```
backend/
├── pyproject.toml            # 相依與版本鎖定（取代 package.json）
├── app/
│   ├── main.py               # FastAPI() + lifespan + middleware 掛載 + router 註冊（≒ app.js）
│   ├── server.py             # uvicorn 進入點（≒ server.js）
│   ├── config/
│   │   ├── settings.py       # pydantic-settings（≒ config/env.js，含 CORS 正式環境檢查）
│   │   ├── db.py             # asyncpg Pool + query() + transaction()（≒ config/db.js）
│   │   └── business_tables.py
│   ├── routers/              # ≒ routes/*.js，一個 APIRouter 一個檔
│   ├── services/             # ≒ services/*.js，函式簽名一對一搬
│   ├── repositories/         # ≒ repositories/*.js，手寫 SQL 原字串搬過來
│   ├── schemas/              # ≒ validators/*.js，Pydantic v2
│   ├── middleware/
│   │   ├── auth.py           # authenticate / authorize（FastAPI Depends）
│   │   ├── security_headers.py
│   │   └── errors.py         # ≒ errorHandler.js
│   ├── jobs/
│   ├── utils/
│   │   ├── datetime.py  jwt.py  password.py  logger.py  errors.py
│   │   └── clock.py          # 【新】get_virtual_now()，見第 3.3 節第 19 項
│   └── db_scripts/           # migrate.py / seed.py / reset.py（取代 db/scripts/*.js）
└── tests/                    # pytest
```

`db/migrations/*.sql` 與 `db/seed/*.sql` **路徑與內容格式不變**（seed 只改資料值，見第 13、20 項）。

### 2.2 套件對照與鎖定版本

| Node | Python | 備註 |
|---|---|---|
| express@5.2.1 | `fastapi` + `uvicorn[standard]` | |
| pg@8.23.0 | **`asyncpg`** | 維持無 ORM。asyncpg 同樣用 `$1` 佔位符，SQL 幾乎可原字串搬 |
| zod@4.4.3 | `pydantic` v2 + `pydantic-settings` | |
| bcryptjs@3.0.3 | **`bcrypt`（直接用，不要 passlib）** | passlib 已停止維護、與 `bcrypt>=4.1` 有 `__about__` 相容性崩潰。salt rounds 仍鎖 10：`bcrypt.gensalt(rounds=10)` |
| jsonwebtoken@9.0.3 | **`PyJWT`（不要 python-jose）** | python-jose 長期無人維護且有 CVE 紀錄；PyJWT 的 `jwt.encode/decode` 與 `exp` 行為對得上 |
| cors + helmet | `CORSMiddleware` + 自寫 `SecurityHeadersMiddleware` | 見 2.4 |
| nodemailer@9.0.5 | `aiosmtplib` | 容錯規則**原封不動**（見 2.5） |
| pino@10.3.1 | `structlog`（JSON formatter） | `NODE_ENV=test` → 靜音，對齊現況 |
| `setInterval` 排程 | `APScheduler` 的 `AsyncIOScheduler`，由 `lifespan` 啟停 | |
| vitest + supertest | `pytest` + `pytest-asyncio` + `httpx.AsyncClient(transport=ASGITransport(app))` | |
| dotenv@17.4.2 | `python-dotenv`（`pydantic-settings` 內建支援） | |
| — | `openpyxl` | 第 21 項匯出 |

Python 版本鎖 **3.12**（Render 用 `PYTHON_VERSION` 環境變數指定）。

### 2.3 API contract 保真（最高優先，違反即前端／e2e 全掛）

> ⚠️ **這是整個轉譯最容易翻車的三個點，務必先寫測試再寫實作。**

1. **錯誤回應形狀**：現況一律 `{ "error": { "message": ..., "code": ... } }`。
   FastAPI 預設 `HTTPException` 回 `{"detail": ...}`、`RequestValidationError` 回 **422**。
   必須在 `main.py` 註冊 exception handler 覆寫：
   - `AppError`（自訂）→ `{"error": {"message", "code"}}`，狀態碼照帶
   - `RequestValidationError` → **400**（不是 422！）+ `code="VALIDATION_ERROR"`，
     message 取**第一個** issue 的訊息（對齊現況的 `firstIssueMessage()`）
   - `asyncpg` 例外 → 依 SQLSTATE 轉譯：`23505`/`23P01` → 409、`23503` → 400，
     訊息與 code 完全照抄 `errorHandler.js` 的 `PG_ERROR_MESSAGE`
   - 其餘 → 500 `{"error": {"message": "伺服器發生未預期的錯誤，請稍後再試。"}}`（**無 code 欄位**）
2. **日期／時間序列化**：現況 `punch_date` 由 SQL `to_char(punch_date,'YYYY-MM-DD')` 產生字串，
   時間欄位由 `pg` 回 JS `Date` → JSON 為 ISO-8601 帶 `Z`。Python 端需統一序列化為
   `.isoformat()` 且把 `+00:00` 換成 `Z`。**前端 `date-fns` 直接吃這些字串，格式差一個字元就顯示壞掉。**
3. **`NUMERIC(5,2)` 回傳型別**：`pg` 回字串、asyncpg 回 `Decimal`。JSON 序列化 `Decimal` 會噴錯，
   必須在 pool 的 `init` 註冊 `set_type_codec('numeric', ...)` 轉 `float`，讓 `work_hours`／`hours`
   維持現況的數字語意。**這條漏掉會讓所有出勤／請假 API 500。**

### 2.4 CORS + 安全 headers

- `CORSMiddleware(allow_origins=<逗號切分>, allow_credentials=False)`，預設 `http://localhost:5173`。
- **正式環境檢查原封不動保留**：`settings.py` 載入後若 `NODE_ENV==production` 且
  `CORS_ORIGINS` 未設或為 `*` → 印中文錯誤訊息並 `sys.exit(1)`。
- `SecurityHeadersMiddleware` 對齊 helmet 8 預設值：`X-Content-Type-Options: nosniff`、
  `X-Frame-Options: SAMEORIGIN`、`Strict-Transport-Security: max-age=15552000; includeSubDomains`、
  `Referrer-Policy: no-referrer`、`Cross-Origin-Opener-Policy: same-origin`、
  `Cross-Origin-Resource-Policy: same-origin`、`Origin-Agent-Cluster: ?1`、
  `X-DNS-Prefetch-Control: off`、`X-Download-Options: noopen`、
  `X-Permitted-Cross-Domain-Policies: none`、`X-XSS-Protection: 0`，
  以及 helmet 的預設 CSP 字串。

### 2.5 SMTP 容錯（一字不改地保留）

`app/services/mailer.py`：`is_smtp_configured()` = `SMTP_HOST and SMTP_USER and SMTP_PASS`。
未設定 → `logger.info` 輸出【模擬發信】中文訊息，回 `{"ok": True, "simulated": True}`。
已設定但 `aiosmtplib.send()` 拋錯 → `logger.error` 後回 `{"ok": False}`。
`create_user()` 以 `asyncio.create_task(...)` 送出且**不 await**，
**任何情況下都不得讓 `POST /api/users` 失敗**。

### 2.6 資料庫連線

```python
def _resolve_connection_string():   # NODE_ENV=test 必須用 TEST_DATABASE_URL，否則 raise
def _resolve_ssl(conn_str):         # /localhost|127\.0\.0\.1|@postgres[:/]/ → None，其餘 → SSLContext(check_hostname=False, verify_mode=CERT_NONE)
```

判斷式的正規表示式**原字串照抄**，Docker 內部主機名 `postgres` 與 Neon SSL 行為完全對齊。
`transaction()` 用 `async with pool.acquire() as conn: async with conn.transaction():`，
交易內所有查詢必須用同一個 `conn`（對齊現況註解的規則）。

### 2.7 npm workspace 拆解

- 根 `package.json`：`workspaces` 移除 `"backend"`，只留 `"frontend"`；
  `test:backend` 改為 `python -m pytest backend/tests`；`db:migrate/seed/reset` 改呼叫
  `python -m app.db_scripts.migrate` 等。
- 刪除 `backend/package.json`、`backend/vitest.config.js`、`backend/src/`、`backend/tests/*.js`。
- **`db/scripts/*.js` 必須一併移除並改寫成 Python**：`demoSeed.js` 會 `import { calculateWorkHours }`，
  後端換語言後這個相依就斷了，Node 版 seed 腳本無法繼續使用。
- `e2e/playwright.config.js` 的 `webServer[0].command` 由 `node src/server.js` 改為
  `python -m app.server`（**只改啟動指令，測試斷言一律不動**）。

---

## 3. Part 2：功能修訂（22 項，三批次）

> 每批次一個 commit。批次內項目可並行實作。

### 3.0 新增遷移檔 `db/migrations/003_v13_expansion.sql`

依現有慣例（`IF NOT EXISTS`／可重複執行）新增：

```sql
-- 第 22 項：員工編號
ALTER TABLE users ADD COLUMN IF NOT EXISTS employee_no VARCHAR(20);
CREATE UNIQUE INDEX IF NOT EXISTS users_employee_no_key ON users (employee_no) WHERE employee_no IS NOT NULL;
CREATE SEQUENCE IF NOT EXISTS employee_no_seq START 1;
-- 既有帳號依 id 序回填 EMP2026001...

-- 第 12 項：請假核准後的出勤狀態
ALTER TABLE attendances DROP CONSTRAINT IF EXISTS attendances_status_check;
ALTER TABLE attendances ADD CONSTRAINT attendances_status_check
  CHECK (status IN ('normal','late','absent','holiday_work','on_leave'));

-- 第 16 項：午休設定改為可調（原本 12:00–13:00 寫死在 attendance.service.js）
ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS lunch_start_time TIME NOT NULL DEFAULT '12:00';
ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS lunch_end_time   TIME NOT NULL DEFAULT '13:00';

-- 第 19 項：展示用虛擬時鐘（獨立單列小表，不污染 system_settings 的業務語意）
CREATE TABLE IF NOT EXISTS demo_clock (
  id             INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  real_anchor    TIMESTAMPTZ NOT NULL,   -- 設定當下的「真實時間」
  virtual_anchor TIMESTAMPTZ NOT NULL,   -- 設定當下指定的「虛擬時間」
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 第 19 項：拆掉 attendances 的 updated_at 觸發器（觸發器用 now()，不知道虛擬偏移量）
DROP TRIGGER IF EXISTS trg_attendances_updated_at ON attendances;
```

`backend/app/config/business_tables.py` 要把 `demo_clock` **排除**在 TRUNCATE 名單外
（重置由第 19 項的 reset 邏輯以 UPDATE 處理），`users`／`attendances` 等維持原名單。

---

### 3.1 批次一：純 UI／文案（低風險）

| # | 項目 | 檔案 | 做法 |
|---|---|---|---|
| 1 | 登入頁開啟 README | `frontend/src/pages/LoginPage.jsx` | 加「查看專案說明」按鈕 → 頁內模態框。README 以 `?raw` 匯入 + 極簡 markdown 渲染（**禁止 `dangerouslySetInnerHTML`**，見 SPEC §2.4） |
| 2 | 異常通知帶日期 | `components/MonthlyAttendanceSummary.jsx` + `pages/requests/PunchRequestPage.jsx`、`LeaveRequestPage.jsx` | Link 帶 `?date=<punch_date>`；表單以 `useSearchParams()` 預填 |
| 3 | 遲到列出日期 | 同上（第 68 行） | 遲到區塊比照曠職改成 `<ul>` 列出 `punch_date` |
| 4 | 公假整列不顯示 | `components/LeaveQuotaSummary.jsx` | `quotas.filter(q => q.leave_type !== '公假')`。`LeaveBalancePage.jsx` 保留（詳情頁仍需顯示已用時數） |
| 5 | 文案「已申請，待審核」 | `MonthlyAttendanceSummary.jsx`／`components/RequestStatusBadge.jsx` | |
| 6 | 特休 reason 非必填 | `backend/app/schemas/request.py` + `pages/requests/LeaveRequestPage.jsx` | ⚠️ **DB 的 `leave_type` CHECK 是中文枚舉**（`'事假','病假','特別休假','公假'`），需求描述的 `'annual'` 對應 **`'特別休假'`**。Pydantic 用 `model_validator` 做條件必填；DB 的 `reason TEXT NOT NULL` 不改，特休時後端存空字串 |
| 7 | 「整天」勾選 | `pages/requests/LeaveRequestPage.jsx` | 讀 `GET /api/settings` 的 `work_start_time`／`work_end_time` 帶入 |
| 8 | 角色下拉排除 admin | `pages/admin/UserManagementPage.jsx` | `ROLES` 拆出 `SELECTABLE_ROLES = ['manager','employee']`（`ROLE_LABEL` 保留 admin 供顯示）；`UserRow` 在 `user.role === 'admin'` 時不渲染編輯／刪除按鈕。**後端 `SINGLE_ADMIN_ONLY`／`LAST_ADMIN_PROTECTED` 一律保留** |
| 9 | 狀態欄可展開審核軌跡 | `components/RequestTable.jsx` | 需確認 `request.repository` 的 `findByUser` 有 SELECT `reviewer_id/reviewed_at/review_note` 並 join 出 `reviewer_name`（**若沒有，這是批次一唯一要動後端的地方**） |

### 3.2 批次二：Bug 修正

**#10 員工資訊頁員工看不到 —— 真正的成因不在 RBAC**

- 後端 `GET /api/users` **已經**沒有 `authorize()`（`user.routes.js:9`，符合 SPEC §4.7）；
- 前端 `routes.jsx` 的 `/admin/employees` **也沒有** `RoleGate`；`AppShell` 的 nav 對三種角色開放。
- **真正的原因**：`UserManagementPage.jsx:296` 的
  `Promise.all([getUsers(), getDepartments()])` —— `GET /api/departments` 是
  `authorize('admin','manager')`，**employee 打會 403 → `Promise.all` 整包 reject →
  `.then` 不執行 → `users` 永遠是空陣列**（且只有 `.finally` 沒有 `.catch`，畫面靜默空白）。
- **修法**：改 `Promise.allSettled`，departments 取不到就用 `[]`（部門篩選器改為
  `isAdmin || isManager` 才渲染）。並補 `.catch` 顯示錯誤，不再靜默失敗。
- `GET /api/departments` 的 RBAC **不改**，維持 SPEC §3 的權限矩陣。

**#11 請假時數扣午休**

- `app/services/leave_hours.py::calculate_leave_hours()`：每個工作日的交集改為
  **`[work_start, lunch_start]` 與 `[lunch_end, work_end]` 兩段分別取交集後相加**，
  午休區間讀 `settings.lunch_start_time`／`lunch_end_time`（3.0 新增欄位）。
- **連帶必改**：`db/seed/001_seed.sql:137` 的 `hours` 9 → 8；跨週末測試的斷言同步。

**#12 請假核准 → UPSERT attendances**

- 新增 `app/services/leave_request.py::on_approve(conn, request)`，在
  `routers/leave_request.py` 的 review 端點傳入（**`request_review.py` 狀態機一行都不用改**）。
- 邏輯：對 `[start_time, end_time]` 涵蓋的**每個工作日**（排除週末 + `holidays`）
  `upsert_attendance(..., status='on_leave', work_hours=<該日請假時數>, merge=True)`。
  `punch_in_time`／`punch_out_time` 傳 `None` → SQL 的 `COALESCE` 保留既有打卡（半天假情境）。
- **同一個 `conn`、同一個交易**，任一天失敗全部回滾（`reviewRequest` 的交易邊界已提供）。
- 邊界規則：**整天請假（該日請假時數 ≥ 當日應工作時數）才蓋 `on_leave`，否則保留原 status**，寫進 SPEC。

**#13 seed 假日日期**

- 現況不是硬寫 8/16，是 `CURRENT_DATE - INTERVAL '8 days'`；在 2026-08-24 剛好落在**週日 8/16**。
- 修法：seed SQL 全面改用「往前數 N 個工作日」而非「往前數 N 天」
  （`generate_series` + `EXTRACT(ISODOW)<6` + `NOT EXISTS holidays` 取第 N 筆）。
  同樣要檢查 `overtime_requests` 的 `CURRENT_DATE - 2 days`（在 8/24 是**週六 8/22**）。
- ⚠️ 與第 19 項連動：seed 的 `CURRENT_DATE` 必須改為**虛擬今天**（見 3.3 #19）。

**#14 記住密碼提示** —— 見 0.2 的修法。

**#15 加班最短時數 0.5h**

- 後端 `app/schemas/request.py` 的加班 schema 加 `model_validator` → 時數 < 0.5 回 **400**，
  訊息「加班時數不得少於 0.5 小時（30 分鐘）」，`code="OVERTIME_TOO_SHORT"`。
- 前端 `components/PunchPanel.jsx`：19:00 彈窗前先算
  `overtime_eligible_start`（`punchOut` 回應已含此欄位）到現在的差 —— **< 30 分鐘時
  `PunchOutConfirmDialog` 不渲染「下班打卡並申請加班」按鈕**，只留「處理私人事務」與「取消」。

### 3.3 批次三：業務邏輯與新功能

**#16 午休浮動**

- `app/services/attendance.py` 的 `_lunch_window()` 改為：
  `偏移量 = punch_in_time - 表定 work_start_time`（與 `compute_normal_work_end` 同一個偏移量），
  午休區間 = `[lunch_start + 偏移, lunch_end + 偏移]`。偏移為負（早到）時**不往前推**（clamp 到 0），
  避免 08:00 到班的人午休被推到 11:00。
- 影響 `calculate_work_hours()` 與 `compute_normal_work_end()`，**不影響**
  `daily_target_ms()`／`daily_work_hours()`（那是「表定一天幾小時」，與實際打卡無關）。
- ⚠️ **§4.3 請假時數維持固定午休**（沒有打卡時間可據以浮動）。
  **這個「兩套午休邏輯」必須寫進 README 技術決策**，否則日後一定被當成 bug 提報。

**#17 DB Schema 視覺化**

- `GET /api/admin/schema`（`authorize('admin')`）：查 `information_schema.columns`
  join `table_constraints` + `key_column_usage` 取 PK/FK，
  只回 `table_schema='public'` 且在白名單內的表（**不要回傳整個 public schema**，
  避免把 `demo_clock`／序列等內部物件暴露成「系統設計」）。
- 前端 `pages/admin/SchemaPage.jsx` + nav（admin only）+ route。唯讀，無寫入端點。

**#18 出勤異動顯示** —— 見決策 A。

- `GET /api/attendance/changes`，權限：本人一律可查自己；`admin` 全公司；`manager` 限同部門。
- `components/AttendanceTable.jsx` 加「顯示異動」checkbox，勾選後展開時間軸子列。
- `CompanyAttendancePage.jsx` 的月度匯出走同一支 API。

**#19 虛擬時鐘（全面覆蓋）—— 本批風險最高的一項**

```python
# app/utils/clock.py —— 後端唯一合法取得「現在時間」的入口
CLAMP_MIN       = 2026-08-24 00:00 Asia/Taipei
CLAMP_MAX       = 2026-08-31 23:59 Asia/Taipei
DEFAULT_VIRTUAL = 2026-08-24 09:00 Asia/Taipei

async def get_virtual_now() -> datetime:
    row = await fetch demo_clock (id=1)
    offset = row.virtual_anchor - row.real_anchor
    v = datetime.now(timezone.utc) + offset
    return min(max(v, CLAMP_MIN), CLAMP_MAX)
```

- 加一層 **request-scoped 快取**（同一個請求內多次呼叫回同一個值），
  否則同一次打卡的 `punch_date` 與 `punch_in_time` 有機率跨秒不一致。
- **必須改用 `get_virtual_now()` 的呼叫點清單**（實作時逐一勾掉）：
  - `services/attendance.py`：`punch_in()`／`punch_out()`／`get_today()` 的 `get_business_date()` 與時間戳
  - `repositories/request.py`：`create()` 的 `created_at` 改為**明確傳值**（拿掉 `DEFAULT now()` 依賴）
  - `repositories/request.py`：`update_review()` 的 `reviewed_at`
  - `repositories/attendance.py`：`upsert_attendance` 的 `created_at`／`updated_at`
    （003 遷移已拆掉 `trg_attendances_updated_at` 觸發器）
  - `schemas/request.py`：補打卡「不得為未來日期」用的 `get_business_date()`
  - `jobs/absent_auto_mark.py`：SQL 內的 `CURRENT_DATE` → **改為參數 `$1::date`**，由 Python 傳虛擬今天
  - `jobs/demo_auto_reset.py`：`last_activity_at` 計時基準
  - `db_scripts/seed.py`：seed SQL 內全部 `CURRENT_DATE` → 參數化的虛擬今天
- `GET/POST /api/demo/clock`：**開放給所有已登入角色**（展示需求，README 註明）。
  `demoAutoReset` 觸發重置時把 `demo_clock` 一併設回 `DEFAULT_VIRTUAL`。
- 前端 `components/DemoClockControl.jsx`（放在 `AppShell` header 左上）：
  顯示虛擬時間、點開 datetime picker（`min="2026-08-24T00:00"` `max="2026-08-31T23:59"`）。
- ⚠️ **對 e2e 的正面副作用**：clamp 讓「今天」在 CI 上恆為 8/24–8/31，
  出勤／補打卡的 e2e 不再受實際執行日期漂移影響。但**前提是 seed 也走虛擬今天**，
  否則 seed 資料與「今天」會對不上，`punchRequest.spec.js` 會紅。

**#20 歷史回填 5/1–8/23**

- `backend/app/db_scripts/backfill_history.py`，**且必須併入 `demo_seed.py` 的流程** ——
  否則每次 `POST /api/demo/reset` 的 TRUNCATE 會把回填資料清光。
- 比例建議：`normal` 85%、`late` 8%、`absent` 2%、已核准請假 5%（用固定種子的
  `random.Random(42)` 讓每次重置產出相同資料，展示才穩定）。
- **工時／請假時數一律呼叫既有的 `calculate_work_hours()`／`calculate_leave_hours()`**，不另手刻。
- 與 `absent_auto_mark` 的 60 天回溯視窗（8/24 往前 = 6/25）重疊區段靠
  `ON CONFLICT DO NOTHING` 天然相容。

**#21 匯出模組** —— 見決策 B。

- `POST /api/exports/{kind}`（`kind` ∈ `employees|attendance|room-bookings`），
  body 帶 `filters` 與 `columns`；預設回預覽 JSON，`?format=xlsx` 回
  `StreamingResponse` + `Content-Disposition`。
- 權限：`admin` 全公司；`manager` **在 service 層強制注入** `department_id = 自己的部門`
  （不信任前端傳來的 filter）；`employee` → 403。
- 前端 `pages/ExportPage.jsx`（nav 限 admin／manager）。

**#22 `employee_no`**

- 產號在 `create_user()` 內、與 INSERT **同一個交易**：
  `'EMP' || 年份 || lpad(nextval('employee_no_seq')::text, 3, '0')`。
- **不接受前端傳入**（Pydantic schema 不含此欄位）。
- 既有帳號由 003 遷移依 `id` 序回填；`users` repository 的 SELECT 欄位清單、
  員工資訊頁表格、三種匯出報表全部帶上。

---

## 4. 測試計畫（pytest）

### 4.1 SPEC §9.3 必測邊界（逐條搬移，不得遺漏）

| 測試檔 | 覆蓋 |
|---|---|
| `test_attendance_late_boundary.py` | `08:59:00` normal／`09:10:00` normal／`09:10:01` late |
| `test_room_booking_overlap.py` | 六種拓撲：完全相同、被包含、包含既有、前緣搭到、後緣搭到 → 409；**首尾相接 11:00–12:00 → 201** |
| `test_room_booking_concurrent.py` | `asyncio.gather` 兩筆相同時段 → 恰好一筆 201、一筆 409 |
| `test_punch_request_upsert.py` | `type='in'` 核准後 `punch_out_time` 必須保留（COALESCE） |
| `test_leave_request_hours.py` | 週五~週一跨週末排除週六日 **+ 新增：午休扣除後整天 = 8h（#11）** |
| `test_authorize.py` | employee 打 admin 端點 403；manager 審跨部門 403；任何人審自己的單 403（admin 豁免） |
| `test_auth_login.py` | 帳號不存在與密碼錯誤回**相同**的 401 訊息 |

### 4.2 v1.3 新增測試

- `test_clock.py`：offset 計算正確性、clamp 下界（設 8/23 → 回 8/24 00:00）、
  clamp 上界（設 9/5 → 回 8/31 23:59）、reset 後回到 8/24 09:00
- `test_attendance_changes.py`：join 查詢的申請單時間軸完整性（pending／approved／rejected 都要出現）、
  跨使用者不外洩、manager 跨部門 403
- `test_export.py`：欄位勾選只回選中的欄位、`manager` 的部門範圍強制注入、`employee` 403、
  xlsx 可被 openpyxl 讀回
- `test_user_management.py`：`employee_no` 自動遞增且唯一、
  role='admin' 仍回 `SINGLE_ADMIN_ONLY`（前端隱藏後後端防線仍在）
- `test_leave_approval_attendance.py`（#12）：核准後每個工作日都有 `on_leave` 列、週末不寫入、
  **中途失敗整批回滾**（mock 讓第 2 天拋錯，驗證第 1 天也沒寫進去）
- `test_attendance_flex_lunch.py`（#16）：09:10 到班 → 午休 12:10–13:10；08:00 到班 → 午休不往前推
- `test_overtime_min_hours.py`（#15）：0.4h → 400；0.5h → 201

### 4.3 前端／e2e

- 前端 Vitest 既有測試檔對應更新（`LoginPage.test.jsx` 因 #14 改動需調整）。
- **Playwright §9.2 三大情境的斷言一律不動**，只改 `playwright.config.js` 的 webServer 啟動指令。

---

## 5. CI 與部署調整

**`.github/workflows/ci.yml`**

- `actions/setup-node@v4` **保留**（前端仍是 Node）+ 新增 `actions/setup-python@v5`（3.12）+ pip 快取。
- `services: postgres` 兩個實例 **完全不動**。
- 步驟：`pip install -r backend/requirements.txt` → `python -m app.db_scripts.migrate` →
  `... .seed` → `pytest backend/tests` → `npm ci` → 前端 Vitest → 前端 build → Playwright。
- 環境變數區塊不動（已是明顯假值，無真實密鑰）。

**`render.yaml`**

```yaml
runtime: python
buildCommand: pip install -r backend/requirements.txt
startCommand: cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT
envVars:
  - key: PYTHON_VERSION
    value: "3.12"
```

其餘 envVars（含全部 `sync: false`）**不動**。

**`vercel.json`** 不動（前端未變）。

---

## 6. 文件交付

- `SPEC.md` → **v1.3**，新增「附錄 C：v1.3 修訂對照表」，格式比照附錄 A／B
  （原內容 → 修訂內容 → 理由），22 項逐條列出，並補上 Phase 0 的兩個結論
  （0.1 → 決策 A、0.2 → autocomplete 不是主因）。
  同步更新 §2.2（後端技術棧）、§2.5（鎖定版本表）、§4.3（午休扣除）、§9.3（新增邊界）、§9.4（CI）。
- `README.md` 技術決策章節新增四小節：
  1. **為何第 18 項不建稽核表**（決策 A + 「未來若加直接覆蓋就必須改方案」的觸發條件）
  2. **為何匯出只出 xlsx 不出 PDF**（決策 B，中文字型理由）
  3. **兩套午休邏輯**（出勤浮動／請假固定，說明為何不是 bug）
  4. **虛擬時鐘設計與 8/24–8/31 範圍限制**
  「已知範圍限制」新增：手動登入仍會觸發瀏覽器儲存密碼提示（0.2 的取捨）。

---

## 7. 公開 repo 前的資安檢查（已完成）

| 檢查項 | 結果 |
|---|---|
| `.gitignore` 排除 `.env` | ✅ 已有 `.env`／`.env.local`／`.env.*.local` + `!.env.example` |
| `.gitignore` 排除 `node_modules` | ✅ |
| `.gitignore` 排除 `dist/`、`test-results/` | ✅ 且 `git ls-files` 確認**沒有**被追蹤 |
| Python 產物 | ⚠️ **待補**：`__pycache__/`、`*.py[cod]`、`.venv/`、`venv/`、`.pytest_cache/`、`.ruff_cache/`、`*.egg-info/` |
| `git log --all --full-history -- .env` | ✅ **完全沒有紀錄，`.env` 從未進過版控** |
| 全歷史掃描（`neon.tech`／`ep-*.aws`／`npg_*`／`sk-*`） | ✅ 唯一命中是 `db/migrations/README.md` 內提及 "neon.tech" 的**說明文字**，非密鑰 |
| `render.yaml`／`vercel.json` 硬編碼密鑰 | ✅ 全部 `sync: false`，由 Render 介面填值；`vercel.json` 無任何機密 |
| `.env.example` | ✅ 只有本機 `postgres:postgres` 佔位值與 `please-change-this-...` 提示字串 |

> **結論：不需要改寫 git 歷史，也不需要換密碼。** 唯一動作是把 Python 產物加進 `.gitignore`。

---

## 8. 已知風險與衝突（實作時特別注意）

1. **第 19 項 vs. `DEFAULT now()` 與 `set_updated_at()` 觸發器** —— 資料庫不知道虛擬偏移量。
   003 遷移必須拆掉 `attendances` 的 `updated_at` 觸發器並改由應用層帶值，否則
   「打卡時間是 8/26、`updated_at` 卻是真實今天」會在展示畫面上穿幫。
2. **第 20 項 vs. demo reset** —— 回填資料若不進 seed 流程，第一次閒置自動重置就全沒了。
3. **第 11 項 vs. 既有 seed／測試** —— 9h → 8h 的連鎖修改至少三處（seed SQL、pytest、
   可能還有前端測試的固定值），漏改會紅。
4. **asyncpg 的 `Decimal` 與日期序列化**（2.3 第 2、3 點）—— 這是轉譯後最可能整片 500 的地方，
   建議第一個 commit 就先把出勤查詢的測試跑綠再往下做。
5. **第 12 項的 `on_leave` 與 `absent_auto_mark` 的互動** —— auto-mark 目前用
   `NOT EXISTS(已核准請假)` 排除，第 12 項實作後那些日子本來就有 `on_leave` 列，
   `NOT EXISTS(attendances)` 先擋掉，兩層防護並存不衝突，但測試要涵蓋。
