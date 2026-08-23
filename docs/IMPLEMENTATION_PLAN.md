# Employee Portal — OpenSpec 規劃執行計畫

## Context

專案目錄 `c:\Users\Jamie\Desktop\employee-portal` 目前是全新的 greenfield，**只有一份 `SPEC.md`**，沒有任何程式碼、沒有 git repo、沒有 `openspec/` 目錄。

`SPEC.md` 描述的是一套完整的全端員工管理系統（打卡 / 補打卡 / 請假 / 加班 / 場地預約 + RBAC + 部署到 Vercel/Render/Neon），規模遠超單次實作能安全吞下的量。你的意圖是：**由 Opus 先把 OpenSpec 的規格、流程與測試全部訂死，再切換到 Sonnet 逐批實作**。

因此這回合的產出**不是程式碼**，而是「一份 Sonnet 可以照著無腦執行、且每一步都有可驗證測試」的 OpenSpec 工作包。

### 環境掃描結果
| 項目 | 狀態 |
|---|---|
| Node / npm | v24.18.0 / 11.16.0 ✅ |
| git | 2.55.0 ✅（repo 尚未 init） |
| Docker Desktop | **4.87.0 已安裝且引擎執行中**（`ServerVersion=29.7.2`）✅ |
| `docker` 指令 | ⚠️ 不在本 VSCode session 的 PATH（安裝前的舊 PATH 快取）→ **關掉 VSCode 重開即可，不需重開機、不需登入 Docker Hub** |
| OpenSpec CLI | 1.6.0 全域安裝，schema = `spec-driven`（proposal → specs → design → tasks） |

### 已確認的決策
1. **本機 DB**：照 SPEC 原案走 docker-compose（Postgres + pgAdmin）。
2. **Auth**：**Bearer Token**（localStorage + `Authorization` header），README 寫明「為何不用 HTTP-only Cookie」的取捨。
3. **測試層級**：後端 Vitest + Supertest（整合）、前端 Vitest + RTL（元件）、Playwright（E2E）三層全做。
4. **切分粒度**：**6 個 OpenSpec change**，依序 apply。
5. **CI**：完整 GitHub Actions（postgres service + 三層測試全跑）。

---

## 交付物（本回合 Opus 要產出的東西）

> **狀態：規劃階段已完成**（2026-08-23）。以下 7 項交付物皆已產出，6 個 change 全數通過 `openspec validate --strict`，共 499 個任務待實作。
> 本檔為專案內正本，維護以此份為準。

1. **就地修訂 `SPEC.md` → v1.1**（見下方修訂清單），讓規格書本身就是正確的，而不是把修正藏在計畫裡
2. `git init` + `.gitignore` + 首次 commit（讓 Sonnet 的每個 change 都能獨立 commit / 回溯）
3. `docs/IMPLEMENTATION_PLAN.md`（本計畫的專案內正本）
4. `openspec init --tools claude`
5. **6 個 change 目錄，每個含完整四件套**：`proposal.md` → `specs/` → `design.md` → `tasks.md`
6. 一份 `openspec/project.md`（專案慣例、技術棧鎖版、命名規則、測試指令）
7. 最後跑 `openspec validate --strict` 全綠

實際操作方式：對每個 change 呼叫 `openspec-propose` skill（一次生完四件套），必要時用 `openspec-update-change` 修正一致性。

### `SPEC.md` v1.1 修訂清單
| 節次 | 修訂內容 | 理由 |
|---|---|---|
| §2 技術棧 | bcrypt → **bcryptjs**，並補上全部套件的鎖定版本 | `bcrypt@6` 原生模組在 Node 24 / Windows / Alpine 三處都有編譯失敗風險 |
| §2 前端 | 註明 Tailwind **v4 CSS-first**（`@tailwindcss/vite` + `@theme`，無設定檔） | v3 寫法會靜默失效 |
| §2 認證 | 「JWT + HTTP-only Cookie / Bearer Token」→ **明確定為 Bearer Token**，附取捨理由 | 原文二擇一未定案，實作時會反覆搖擺 |
| §4.2 覆蓋邏輯 | UPSERT 的 `DO UPDATE` 補上 **`COALESCE`** 寫法 | 原文只防 500，未防 `type='in'` 補單把下班時間清成 NULL 的資料遺失 |
| §4.4 衝突演算法 | 保留原 SELECT 預檢，**新增 DB 層 `EXCLUDE USING gist` 約束** | 原解法是 check-then-act 的 TOCTOU race，多 instance 下仍會 double booking |
| §5 Schema | 全欄位改 `TIMESTAMPTZ`；註明 `punch_date` 須以 `AT TIME ZONE 'Asia/Taipei'` 推導；補 `work_hours`、`updated_at` 觸發器與索引 | 用 UTC 日期會讓台灣早上 8 點打卡記成前一天，並污染補打卡 UPSERT |
| §6 避坑清單 | 新增第 5 點「時區處理規範」、第 6 點「測試資料庫隔離策略」 | 兩者都是會反覆咬人的坑，值得升格成規範 |
| §8 Roadmap | 對應到 6 個 OpenSpec change 名稱，並補上各階段測試驗收條件 | 讓 Roadmap 與實際執行單位一致 |

---

## 技術棧鎖版（已查證 npm registry，寫進 `openspec/project.md` 讓 Sonnet 不用猜）

**後端**：`express@5.2.1`、`pg@8.23.0`、`bcryptjs@3.0.3`、`jsonwebtoken@9.0.3`、`zod@4.4.3`、`cors@2.8.6`、`helmet@8.3.0`、`nodemailer@9.0.5`、`dotenv@17.4.2`、`pino@10.3.1`
**前端**：`react@19.2.8`、`react-router-dom@7.18.2`、`vite@8.2.2`、`tailwindcss@4.3.3` + `@tailwindcss/vite@4.3.3`、`lucide-react@1.33.0`、`axios`、`date-fns@4.4.0`
**測試**：`vitest@4.1.11`、`supertest@7.2.2`、`@testing-library/react@16.3.2`、`@playwright/test@1.62.1`

### 三個必須寫進 project.md 的版本陷阱
- **用 `bcryptjs` 取代 `bcrypt`**：SPEC 寫 bcrypt，但 `bcrypt@6` 是原生 C++ 模組，Node 24 + Windows + Alpine 容器三種環境都有 prebuilt binary 缺失導致 `node-gyp` 編譯失敗的風險。`bcryptjs@3` 是純 JS、API 相容、雜湊格式相同（`$2a$`/`$2b$`），零編譯風險。這是本專案最容易卡死人的一個坑。
- **Tailwind v4 是 CSS-first**：沒有 `tailwind.config.js`，改用 `@tailwindcss/vite` plugin + CSS 內 `@import "tailwindcss"` 與 `@theme { --color-* }` 定義設計 token。任何 v3 的寫法都會靜默失效。
- **Express 5**：async handler 拋錯會自動進 error middleware（不需 `express-async-errors`）；路由萬用字元語法改變（`*` 需寫成 `/*splat`）。

---

## 6 個 Change 的規劃

### 1. `bootstrap-foundation` — 骨架、資料庫、測試基礎建設
**範圍**：monorepo 結構（root npm workspaces + `backend/` + `frontend/` + `db/` + `e2e/`）、`docker-compose.yml`（`postgres:16-alpine` 5432 + `postgres_test` 5433 + `dpage/pgadmin4` 5050）、`db/migrations/001_init.sql`（SPEC §5 全部 9 張表）、`db/seed/001_seed.sql`、Express app 骨架 + `GET /api/health`、`config/db.js`（Pool + SSL 自動偵測）、Vite/React/Tailwind v4 骨架與深色科技風 token、三套測試 runner 設定。

**關鍵設計決策**
- **時區**：所有時間欄位用 `TIMESTAMPTZ` 存 UTC；`attendances.punch_date` 是 `DATE`，其值必須由後端以 `(now() AT TIME ZONE 'Asia/Taipei')::date` 計算，**不可**直接用 UTC 日期 —— 否則台灣時間 08:00 打卡會被記成前一天，這個 bug 會一路污染補打卡的 UPSERT 邏輯。
- **SSL 自動偵測**：`ssl: process.env.DATABASE_URL?.includes('localhost') || ... ? false : { rejectUnauthorized: false }`（SPEC §6.2）。
- **測試 DB 隔離**：獨立的 `postgres_test` 容器（port 5433，DB 名 `employee_portal_test`）。每個測試檔 `beforeEach` 執行 `TRUNCATE ... RESTART IDENTITY CASCADE` + 重跑 seed，測試間零污染。CI 用 GitHub Actions 的 `services: postgres` 走同一套 helper。

**Schema 補強（SPEC 未寫但必要）**
- `attendances`：`UNIQUE(user_id, punch_date)`（SPEC 已要求）+ `work_hours NUMERIC(5,2)`
- `room_bookings`：`EXCLUDE USING gist` 排除約束（見 change 5 說明）→ 需 `CREATE EXTENSION IF NOT EXISTS btree_gist;`
- 全表加 `created_at`/`updated_at` + `updated_at` 觸發器
- 常用查詢索引：`attendances(user_id, punch_date)`、`*_requests(status, user_id)`、`room_bookings(room_id, start_time)`

**測試**：`GET /api/health` 200；migration 可重複執行（冪等）；seed 後三組 demo 帳號存在且 `is_first_login = true`；`UNIQUE(user_id, punch_date)` 重複插入確實拋 `23505`。

---

### 2. `auth-and-rbac` — 認證、首登改密碼、權限中介層
**API**：`POST /api/auth/login`、`GET /api/auth/me`、`POST /api/auth/change-password`
**中介層**：`authenticate`（解析 Bearer）、`authorize(...roles)`、`assertSameDepartment`（manager 只能碰同部門）
**前端**：`AuthContext`、`ProtectedRoute`、`LoginPage`（三顆一鍵代入按鈕）、`ForcePasswordChangePage`、axios instance + 攔截器（401 自動登出 + **3 秒未回應顯示冷啟動 banner**，SPEC §7.2）

**避坑（SPEC §6.1 點名的那個坑）**：`change-password` 必須在**同一個 UPDATE 語句**內同時寫 `password_hash` 與 `is_first_login = false`，並 `RETURNING` 驗證 `rowCount === 1`；且此 API 走的是「已通過 authenticate 的 token」，不可要求使用者重新提供舊 token 以外的東西。首登狀態的判斷來源只有一個 —— DB 的 `is_first_login`，前端不得自行快取推論。

**測試**
- 整合：正確/錯誤密碼、不存在帳號一律回 401（不洩漏帳號是否存在）；`/me` 無 token 401、壞 token 401；改密碼後舊密碼登入失敗、新密碼成功、`is_first_login` 變 `false`；`authorize` 對 employee 打 admin 端點回 403。
- 前端：LoginPage 三顆按鈕正確填入帳密；冷啟動 banner 在 3 秒後出現、回應後消失。
- **E2E（SPEC Phase 4 驗收 1）**：用 `employee@demo.com` 登入 → 被強制導向改密碼頁 → 改完 → 進 Dashboard → 登出 → 用新密碼可再登入。

---

### 3. `attendance-punch` — 上下班打卡與系統設定
**API**：`POST /api/attendance/punch-in`、`POST /api/attendance/punch-out`、`GET /api/attendance/me`、`GET /api/attendance`（admin 全公司）、`GET|PUT /api/settings`（admin）
**判定邏輯**：`punch_in_time > work_start_time + grace_period_minutes` → `late`，否則 `normal`。
**前端**：Dashboard 打卡面板（今日狀態即時反映）、個人出勤紀錄表、Admin 系統設定頁。

**測試**
- **遲到邊界（三點測試）**：設定 09:00 + 寬限 10 分 → 09:10:00 判 `normal`、09:10:01 判 `late`、08:59 判 `normal`。這種邊界是最容易寫成 `>=` 而錯的地方。
- 同日重複 punch-in → 409（非 500）；未 punch-in 就 punch-out → 400；工時計算正確到小數點兩位；employee 打 `GET /api/attendance`（全公司）→ 403。

---

### 4. `requests-workflow` — 補打卡 / 請假 / 加班 與審核工作流
**API**（三組同構）：`POST /api/{punch|leave|overtime}-requests`、`GET .../me`、`GET .../pending`（審核清單）、`PATCH .../:id/review`（approve / reject + 備註）
**共用審核 service**：狀態機只允許 `pending → approved|rejected`；重複審核回 409；manager 只能審同部門且**不能審自己的單**；admin 全域。

**核心避坑（SPEC §4.2，明確點名的 500 錯誤）**：補打卡核准時對 `attendances` 執行
```sql
INSERT INTO attendances (user_id, punch_date, punch_in_time, punch_out_time, status)
VALUES ($1, $2, $3, $4, $5)
ON CONFLICT (user_id, punch_date)
DO UPDATE SET punch_in_time = COALESCE(EXCLUDED.punch_in_time, attendances.punch_in_time),
              punch_out_time = COALESCE(EXCLUDED.punch_out_time, attendances.punch_out_time),
              status = EXCLUDED.status,
              updated_at = now();
```
`COALESCE` 是關鍵：type = `in` 的補單只帶上班時間，若直接覆蓋會把原本的下班時間清成 NULL。整段核准流程（更新申請單 + UPSERT 出勤）必須包在**同一個 transaction**。

**請假時數計算**：以工作日（週一～五）逐日切分，每日僅計入 `work_start_time`～`work_end_time` 的交集區間，週末不計。這比「總時數 ÷ 24 × 8」正確得多。

**測試**
- **UPSERT 雙情境**：對「當日已有出勤紀錄」的日期核准補打卡 → 200 且紀錄被覆蓋（**不得 500**）；對「當日無紀錄」的日期核准 → 200 且新增一筆。
- `type='in'` 的補單核准後，原有的 `punch_out_time` 必須保留。
- 重複審核同一張單 → 409；manager 審跨部門單 → 403；manager 審自己的單 → 403。
- 請假時數：跨週末的申請（週五～週一）時數需正確排除週六日。
- **E2E（SPEC Phase 4 驗收 2）**：employee 送出補打卡 → 切 manager 帳號核准 → 切回 employee 看到出勤紀錄已更新且狀態改變。

---

### 5. `venue-booking` — 場地預約與時段衝突阻擋
**API**：`GET /api/rooms`、`GET /api/room-bookings?room_id=&date=`、`POST /api/room-bookings`、`PATCH /api/room-bookings/:id/cancel`、`DELETE`（admin 強制釋放）
**前端**：日期選擇 + 四個場地的時間軸／甘特圖（顏色方塊標示佔用），衝突時 UI 明確指出衝突時段與預約人。

**關鍵技術說明（值得展開，因為 SPEC 給的解法有隱藏缺陷）**
SPEC §4.4 給的重疊檢查 SQL 邏輯正確（`start < new_end AND end > new_start` 是標準的區間重疊判定，且天然允許「首尾相接」不算衝突），但它是一個 **check-then-act 的 TOCTOU race**：兩個請求同時 SELECT 都查到沒衝突，然後兩個都 INSERT 成功 → double booking 照樣發生。在 Render 這種多 instance 環境下這不是理論問題。

**採兩層防護**：
1. **應用層**：照 SPEC 做預檢，命中就回 **409 並附上衝突的時段與預約人姓名**（給使用者好訊息）。
2. **資料庫層（真正的保證）**：
```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE room_bookings ADD CONSTRAINT no_double_booking
  EXCLUDE USING gist (
    room_id WITH =,
    tstzrange(start_time, end_time, '[)') WITH &&
  ) WHERE (status = 'confirmed');
```
`'[)'` 半開區間讓 10:00 結束與 10:00 開始不算重疊，與應用層判定完全一致。攔到 `23P01` 例外時同樣轉譯成 409，不讓它變 500。

**測試**（重疊的六種拓撲，一個都不能少）
| 情境 | 既有 09:00–11:00 | 預期 |
|---|---|---|
| 完全相同 | 09:00–11:00 | 409 |
| 被包含 | 09:30–10:30 | 409 |
| 包含既有 | 08:00–12:00 | 409 |
| 前緣搭到 | 08:00–10:00 | 409 |
| 後緣搭到 | 10:00–12:00 | 409 |
| **首尾相接** | 11:00–12:00 | **201（必須允許）** |

外加：不同場地同時段 → 201；`cancelled` 的預約不擋新預約；併發測試（`Promise.all` 同時送兩筆相同時段）→ 恰好一筆 201、一筆 409（驗證 EXCLUDE 約束真的生效）；employee 取消他人預約 → 403、admin 可以。
**E2E（SPEC Phase 4 驗收 3）**：時間軸上預約一段 → 再訂重疊時段 → 看到 409 錯誤提示含衝突人姓名。

---

### 6. `demo-and-deploy` — 展示特化、CI 與部署設定
**範圍**
- `POST /api/demo/reset`（admin only）：單一 transaction 內 `TRUNCATE ... RESTART IDENTITY CASCADE` 後重跑 seed，回傳各表筆數摘要。
- SMTP 容錯 mailer（SPEC §6.4）：無 `SMTP_*` 環境變數時以 `console.log` 印出信件內容並回傳成功，**絕不中斷建立帳號的 API**。
- 員工/部門管理 CRUD（admin）+ 部門成員檢視（manager）。
- `render.yaml`、`vercel.json`、`.env.example`、Neon 遷移腳本、README（架構圖 / 截圖 / 技術取捨說明，含 Bearer vs Cookie 的理由）。
- **GitHub Actions CI**：`services: postgres:16` → 跑 migration + seed → backend Vitest → frontend Vitest → build → Playwright（含 `actions/upload-artifact` 上傳失敗截圖與 trace）。

**測試**：demo reset 後三組帳號 `is_first_login` 回到 `true`、各表筆數符合預期、非 admin 呼叫 → 403；SMTP 未設定時建立使用者仍回 201。

---

## Change 之間的依賴

```
bootstrap-foundation
        └─> auth-and-rbac
                ├─> attendance-punch ──> requests-workflow
                └─> venue-booking
                        └─> demo-and-deploy （需前面全部完成）
```
`requests-workflow` 依賴 `attendance-punch`（UPSERT 目標表的行為要先定義好）；`demo-and-deploy` 的 seed 與 E2E 涵蓋全部模組，必須最後做。

---

## 驗證方式

**Opus 這回合（規劃）完成的判準**
```bash
openspec list                    # 應列出 6 個 change
openspec validate --strict       # 全綠
openspec show <change> --json    # 抽查 specs 的 requirement/scenario 結構完整
```
再人工掃一遍：SPEC §6 避坑清單四點、§7 作品集三功能、§3 RBAC 矩陣每一格，都要能在某個 change 的 spec 裡找到對應 requirement。

**Sonnet 實作階段每個 change 的完成判準**
```bash
docker compose up -d                     # 需先重開 VSCode 讓 docker 進 PATH
npm run db:migrate && npm run db:seed
npm run test:backend                     # Vitest + Supertest
npm run test:frontend                    # Vitest + RTL
npm run test:e2e                         # Playwright
```
全綠 + `openspec status <change>` 顯示 tasks 全勾 → `openspec archive <change>` → 進下一個。

**最終端到端驗收**（SPEC Phase 4 三大情境，由 Playwright 自動化涵蓋）
1. 首次登入被強制改密碼，改完能用新密碼登入。
2. 補打卡核准後直接覆蓋當日出勤紀錄，不出現 500。
3. 會議室重疊時段被擋下並回 409 附衝突資訊。

---

## 交棒給 Sonnet 的流程

1. **關掉 VSCode 重開**（拿到 `docker` 指令）。
2. 切換模型至 Sonnet。
3. 依序執行：`/opsx:apply bootstrap-foundation` → 驗證 → `/opsx:archive` → 下一個，共 6 輪。
4. 每個 change 實作完 commit 一次，方便出錯時回溯。
