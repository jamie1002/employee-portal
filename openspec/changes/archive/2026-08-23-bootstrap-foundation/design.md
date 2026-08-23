## Context

專案為 greenfield，僅有 `SPEC.md`。本機已具備 Node 24.18、npm 11.16、git 2.55 與 Docker Desktop 4.87（引擎執行中）。最終部署目標為 Vercel（前端）+ Render（後端）+ Neon.tech（資料庫），因此地基必須從第一天就同時滿足「本機 Docker」與「雲端 serverless Postgres」兩種環境。

這個 change 的產出不含任何業務邏輯，但它決定了後續五個 change 的正確性上限。

## Goals / Non-Goals

**Goals:**

* 一行 `docker compose up -d` + `npm run db:reset` 即可得到完整可用的本機環境。
* 資料庫 schema 一次到位，涵蓋後續全部模組所需的表、約束與索引，之後只新增遷移不改舊檔。
* 把三個高風險的正確性前提（時區推導、唯一約束、排除約束）在地基層鎖死，並用測試釘住。
* 測試可任意順序執行、不污染開發資料、不需手動前置準備。

**Non-Goals:**

* 不實作任何 API 業務端點（`/api/health` 除外）。
* 不實作登入、頁面路由與 UI 元件（僅建立可啟動的骨架與設計 token）。
* 不處理雲端部署設定（`render.yaml` / `vercel.json` 留待 `demo-and-deploy`）。
* 不做資料庫遷移版本追蹤表；本階段以「編號檔案 + 冪等 DDL」處理即可，複雜度尚不值得引入 migration 框架。

## Decisions

### 決策 1：`punch_date` 以台北時區推導，而非 UTC 日期

**做法**：所有營業日的取值一律經 `(now() AT TIME ZONE 'Asia/Taipei')::date`，並封裝於 `utils/datetime.js`。

**不這樣做會壞在哪**：容器與 Render 的預設時區是 UTC。台北時間今日 08:00 對應 UTC 前一日 00:00。若直接用 UTC 日期，早班打卡會被寫到前一天的紀錄列。這個錯誤不會報錯，而是會沿著 `UNIQUE(user_id, punch_date)` 一路傳染 —— 補打卡核准時的 UPSERT 會鎖到錯誤的目標列，覆蓋掉不該覆蓋的資料。等到發現時，已經是三個 change 之後，且資料已經髒了。

**為何不選另一個方案**：另一個常見做法是把容器時區設為 `Asia/Taipei`（`TZ=Asia/Taipei`）。不採用是因為它在 Render / Neon 上不可靠 —— 我們無法保證託管平台的容器時區，而一旦某個環境的時區不同，行為就會分歧且極難重現。把時區當成應用層的顯式參數，比當成環境的隱含屬性安全得多。

### 決策 2：時間點欄位一律 `TIMESTAMPTZ`，不用 `TIMESTAMP`

**做法**：所有時間點欄位使用 `TIMESTAMPTZ`（PostgreSQL 內部存 UTC）。

**不這樣做會壞在哪**：`TIMESTAMP`（無時區）在 PostgreSQL 中只是一串沒有語意的數字，轉換時完全依賴 session 的 `TimeZone` 設定。開發機、CI、Render 三者的 session 時區若有任何不同，同一筆資料會被解讀成不同的絕對時間，且**不會有任何錯誤訊息**。

**為何不選另一個方案**：把時間存成字串或 epoch 整數可以完全迴避時區問題，但會失去 PostgreSQL 的區間運算能力 —— 而 §4.4 的 `tstzrange` 排除約束正好需要它。

### 決策 3：場地衝突用資料庫排除約束，而非僅靠應用層 SELECT 預檢

**做法**：`room_bookings` 加上 `EXCLUDE USING gist (room_id WITH =, tstzrange(start_time, end_time, '[)') WITH &&) WHERE (status = 'confirmed')`，並在本 change 就建好（雖然使用它的邏輯在 `venue-booking`）。

**不這樣做會壞在哪**：`SPEC.md` 原始的 SELECT 預檢是典型的 check-then-act (TOCTOU) 競態。兩個並行請求可以同時查到「無衝突」，然後兩個都成功 INSERT。這在 Render 多 instance、或單 instance 但 Node 事件迴圈交錯時都會真實發生，而且是機率性的 —— 展示時很可能不出事，但它就是壞的。

**為何在 bootstrap 就建**：約束屬於 schema，schema 一次到位可以避免 `venue-booking` 階段還要改動已存在的遷移檔。同時本 change 的測試就能直接驗證約束行為（繞過應用層直接插入），把「約束真的生效」這件事釘死。

**半開區間 `'[)'` 的理由**：讓「前一場 10:00 結束、後一場 10:00 開始」不算重疊。這與 §4.4 應用層判定式 `start < new_end AND end > new_start` 的行為完全一致。兩層規則必須一致，否則會出現「應用層放行、資料庫擋下」的 500，或反之的漏擋。

### 決策 4：獨立的測試用 PostgreSQL 容器，而非共用開發資料庫的另一個 database

**做法**：`docker-compose.yml` 起兩個 Postgres 服務，測試用的監聽 5433、資料放 tmpfs。

**不這樣做會壞在哪**：測試 helper 每次都要 `TRUNCATE ... CASCADE`。只要環境變數有一次讀錯（例如 `.env` 覆蓋了 `.env.test`），開發者累積的手動測試資料就會在無預警下被清空。實體隔離讓「連錯」這件事變成連不上，而不是清錯。

**額外防護**：helper 在執行任何清空動作前，先檢查目標資料庫名稱是否以 `_test` 結尾，不符即中止。兩道防線都很便宜，而誤刪開發資料的代價很高。

**為何不選 testcontainers**：`testcontainers` 每次測試自動起容器更乾淨，但啟動成本高（每次數秒）、在 Windows + WSL2 下偶有不穩，且 CI 上 GitHub Actions 的 `services:` 已經提供等價能力。對這個規模的專案，固定容器 + TRUNCATE 的投資報酬率更好。

### 決策 5：遷移用「編號 SQL 檔 + 冪等 DDL」，不引入遷移框架

**做法**：`db/migrations/00N_*.sql` 依檔名排序執行，全部 DDL 使用 `IF NOT EXISTS`；`db/scripts/migrate.js` 讀取目錄並依序執行。

**為何不選另一個方案**：`node-pg-migrate` 或 Prisma Migrate 提供版本追蹤與 rollback，但會引入額外的抽象層與設定檔，且 Prisma 還會帶進整套 ORM 與 schema DSL —— 而本專案刻意要展示原生 SQL 能力（UPSERT、排除約束、區間型別），用 ORM 反而會把重點藏起來。冪等 DDL 對「單向、不回滾」的專案已經足夠。

**已知代價**：無法表達「修改既有欄位」這類非冪等操作。約定是：`001_init.sql` 定案後不再修改，後續變更一律新增編號檔並自行處理冪等（例如先 `DROP CONSTRAINT IF EXISTS` 再 `ADD`）。

### 決策 6：Tailwind v4 CSS-first，且明確禁止 `tailwind.config.js`

**做法**：Vite 引入 `@tailwindcss/vite`，設計 token 定義於 CSS 的 `@theme` 區塊。

**不這樣做會壞在哪**：Tailwind v4 完全忽略 `tailwind.config.js`。若沿用 v3 習慣寫了設定檔，**不會有任何錯誤訊息**，只是自訂色票與 content 掃描全部無效，開發者會花很久時間懷疑是 class 名稱寫錯。把「不存在設定檔」寫成可驗證的 scenario，就是為了讓這個坑無法被踩。

### 決策 7：使用 `bcryptjs` 取代 `bcrypt`

**做法**：所有密碼雜湊使用 `bcryptjs@3`，salt rounds 固定 10。

**為何不選 `bcrypt`**：`bcrypt@6` 是原生 C++ addon。本專案要在三種環境執行：Windows 開發機（Node 24）、Alpine 容器、GitHub Actions runner。任一環境缺少對應的 prebuilt binary 就會退回 `node-gyp` 編譯，而 Windows 需要 Visual Studio Build Tools、Alpine 需要 `python3 make g++`。這是「安裝就卡住」等級的阻塞。`bcryptjs` 是純 JS 實作，雜湊格式與 `bcrypt` 相同，兩者產生的 hash 可互相驗證。

**已知代價**：純 JS 實作比原生慢約 3~5 倍。以 salt rounds 10 計算約為每次數十毫秒，對本專案的登入頻率完全無感。

## Risks / Trade-offs

* **`btree_gist` 在 Neon.tech 的可用性**：Neon 支援此擴充，但實作時仍須以 `CREATE EXTENSION IF NOT EXISTS btree_gist;` 實測確認。若某環境不允許建立擴充，退路是改用交易內 `SELECT ... FOR UPDATE` 鎖定該場地的既有預約列 —— 正確但序列化程度較高。此風險須在 `venue-booking` 的驗收前確認。
* **兩個 Postgres 容器的資源占用**：本機多吃約 100~150MB 記憶體。相對於誤刪開發資料的代價，這個成本可接受。
* **冪等 DDL 的表達力上限**：見決策 5 的已知代價。若後續 change 需要複雜的資料轉換遷移，需重新評估是否引入遷移框架。
* **地基一次到位的代價**：本 change 建立了後續 change 才會用到的約束與資料表。好處是 schema 穩定、測試可提前釘住行為；壞處是若後續設計有變，會需要新增遷移檔修正。考量 `SPEC.md` §5 的 schema 已相當明確，這個風險偏低。
