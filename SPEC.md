# 專案需求規格書：企業員工管理與出勤系統 (Employee Portal)

> **版本**：v1.5（2026-08-25 修訂）
> **v1.5 修訂摘要**：使用者實機測試後回報 v1.4 的工時計算 bug 與資料模型設計問題，依範圍
> 分 6 批（0、A–F）完成。核心改動：出勤資料模型從「核准時 UPSERT 覆蓋 `attendances`」
> 改為「讀取時衍生」——`attendances` 只保存原始打卡事實，補打卡／請假核准不再覆寫，
> 生效值（`effective_*`）由新增的 `attendance_effective.py` 於讀取時 join 已核准申請單
> 即時算出，移除 v1.4 為此另外新增的 `original_punch_in_time`／`original_punch_out_time`
> 備份欄位。批 A：正常工時結束時間改為 `min(封頂式, 累積式)`，修正 v1.4 無上限累積模型
> 會把輕微遲到算滿整天工時、極晚到班算到半夜的 bug，並補上秒數截斷。批 C：讀取端與
> 前端 UI 接上生效值，狀態徽章不再「正常」與「早退」同時顯示，出勤查詢新增狀態篩選，
> 首頁本月總覽合併曠職／遲到為單一異常清單。批 D：加班申請解除整點／半點鎖定，改以
> 30 分鐘為單位捨去時數，新增起算點防呆。批 E：匯出報表拆成三個獨立出勤類型（生效／
> 原始／異動紀錄）。批 F：展示種子資料的申請單時序矛盾與 8/10、8/17 劇本矛盾修正。
> 批 0：測試基礎建設修正，pytest 獨立重跑不再需要手動重置 schema。詳細對照見文末
> 「附錄 E：v1.5 修訂對照表」。
>
> **版本**：v1.4（2026-08-25 修訂）
> **v1.4 修訂摘要**：使用者實機測試後回報的 6 大模組缺陷修復，依模組分 5 批完成。
> 批 A：資料庫管理頁新增資料內容預覽（雙檢視切換）、修正種子資料的邏輯矛盾（已核准
> 補卡缺審核者、待審核補卡日卻已有正常打卡）、管理者帳號補齊歷史出勤。批 B：出勤工時
> 演算法新增 `expected_start`（當日應到班時間）概念，修正「已核准請假與實際打卡交互
> 影響」的遲到／工時誤判，新增早退（`is_early_leave`）獨立判定。批 C：下班打卡改為
> 「先完成打卡、再詢問歸屬」，徹底移除依賴瀏覽器真實時間的判斷；展示時鐘套用後改整頁
> 重載；首頁本月出勤總覽改用虛擬時鐘、補齊遲到補單入口與「申請中」即時區塊。批 D：
> 匯出報表新增員工編號／原始出勤資料選項／場地借用部門欄位，主管匯出權限依資料類型
> 分流並修正無部門主管的既有漏洞。批 E：全公司出勤篩選改下拉、展示時鐘 UI 明顯化、
> 異動記錄改顯示實際請假時間區間。詳細對照見文末「附錄 D：v1.4 修訂對照表」。
>
> **版本**：v1.3（2026-08-25 修訂）
> **v1.3 修訂摘要**：後端由 Node.js/Express 全面轉譯為 Python/FastAPI（raw SQL 透過
> `asyncpg`，API 契約逐一比對不變），批次一修正 9 項純 UI／文案缺陷，批次二修正 6 項
> bug（含請假時數扣午休、請假核准回寫出勤、加班最短時數門檻），批次三新增 7 項業務邏輯與
> 新功能：彈性午休浮動、DB Schema 視覺化、出勤異動顯示（join 查詢不建稽核表）、可調展示
> 虛擬時鐘（全面覆蓋「現在時間」）、歷史出勤回填、匯出模組（僅 `.xlsx`）、員工編號
> 自動產生。詳細對照見文末「附錄 C：v1.3 修訂對照表」。
>
> **版本**：v1.2（2026-08-24 修訂）
> **v1.2 修訂摘要**：出勤紀錄改採彈性工時工時計算（午休扣除、正常工時上限、非工作日識別）、新增曠職自動標記排程、新增假別配額系統（特別休假依勞基法第 38 條到職週年制、其餘依曆年制）、新增國定假日管理、員工資訊全員可查（原員工管理／部門成員頁整合）、系統改為唯一管理者且 admin 豁免自審、補打卡同日禁止重複申請、加班以半小時為單位。詳細對照見文末「附錄 B：v1.2 修訂對照表」。
>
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
Python 3.12 + FastAPI (RESTful API, 模組化 Router / Service / Repository 三層架構)。**v1.3 由
Node.js + Express 5 轉譯而來**，維持相同的 API contract（路徑、方法、request/response 格式、
狀態碼），前端與 Playwright e2e 皆未因此改動。詳見文末「附錄 C：v1.3 修訂對照表」。

* **無 ORM**：資料庫存取層以 `asyncpg` 手寫 SQL，維持 v1.1 以來的既有原則（掌控 UPSERT
  `COALESCE` 語法與 `EXCLUDE` 排除約束等 SQL 特定行為）。
* **⚠️ asyncpg 的型別邊界**：DATE／TIME／TIMESTAMPTZ 欄位的查詢參數必須是原生 Python
  `date`/`time`/`datetime` 物件，傳入字串會直接拋例外（不像部分驅動會嘗試隱式轉換）；
  NUMERIC 欄位則透過自訂 type codec 以字串傳遞（不轉 `float`/`Decimal`），對齊 Node 版
  `pg` 驅動預設回傳字串（如 `"8.00"`）並保留宣告的小數位數這一點——這是轉譯時最容易踩雷、
  且會讓前端顯示壞掉的兩個地方。

### 2.3. 資料庫 (Database)
PostgreSQL 16。
* 本地端：Docker Compose 容器化運行（PostgreSQL + pgAdmin 4 + 獨立測試用 Postgres 實例）。
* 雲端正式環境：Neon.tech (Serverless Postgres，支援 SSL 連線)。

### 2.4. 認證與安全 (Auth & Security)

* **JWT 傳輸方式定案為 Bearer Token**（`Authorization: Bearer <token>`，前端存於 `localStorage`）。
  * **選用理由**：前端部署於 Vercel（`*.vercel.app`）、後端部署於 Render（`*.onrender.com`），兩者為不同 site。若採 HTTP-only Cookie，該 Cookie 屬第三方 Cookie，必須設定 `SameSite=None; Secure` + 前端 `withCredentials` + 後端 CORS `credentials: true`，且在 Safari ITP、Brave 與 Chrome 的第三方 Cookie 封鎖政策下有「訪客直接登不進去」的實際風險；同時 `SameSite=None` 等於放棄 SameSite 的 CSRF 防護，需額外實作 CSRF token。
  * **已知取捨**：`localStorage` 可被 JavaScript 讀取，若站台存在 XSS 漏洞則 token 可能外洩。本專案以 React 預設輸出轉義為基礎防線，並**禁止使用 `dangerouslySetInnerHTML`**。此取捨須寫入 README 的技術決策章節。
* **密碼雜湊使用 Python `bcrypt`**。
  * **理由**：官方 `bcrypt` 套件雖為原生擴充，但對常見平台（Linux/macOS/Windows、x86_64/arm64）皆提供預編譯 wheel，`pip install` 不需本機編譯工具鏈，因此不像 Node 版原生 `bcrypt` 那樣有 `node-gyp` 編譯失敗風險（v1.2 因此選用純 JS 的 `bcryptjs`；v1.3 轉譯為 Python 後可直接用官方 `bcrypt`，見附錄 C）。
  * salt rounds 固定為 `10`。

### 2.5. 鎖定版本 (Locked Versions)

實作時一律採用下列版本，避免版本漂移造成 API 不相容：

| 分類 | 套件與版本 |
| :--- | :--- |
| 後端 | `fastapi@0.115.6`、`uvicorn@0.34.0`、`asyncpg@0.30.0`、`pydantic@2.10.4`、`bcrypt@4.2.1`、`PyJWT@2.10.1`、`aiosmtplib@3.0.2`、`structlog@24.4.0`、`APScheduler@3.11.0`、`openpyxl@3.1.5` |
| 前端 | `react@19.2.8`、`react-router-dom@7.18.2`、`vite@8.2.2`、`tailwindcss@4.3.3`、`@tailwindcss/vite@4.3.3`、`lucide-react@1.33.0`、`axios`、`date-fns@4.4.0` |
| 測試 | `pytest@8.3.4`、`pytest-asyncio@0.25.1`、`httpx@0.28.1`、`freezegun@1.5.1`、`@testing-library/react@16.3.2`、`@playwright/test@1.62.1` |

### 2.6. 專案結構 (Monorepo)

```
employee-portal/
├── backend/            # FastAPI API（獨立 Python 專案，見 backend/requirements.txt）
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
| **忘記打卡 / 補打卡** | 提出申請（同日禁止重複）、檢視個人進度 | 審核所屬部門同仁申請 | 審核全公司申請、強制覆蓋出勤紀錄 |
| **請假申請** | 提出申請、查看假況、進度與假別剩餘量 | 審核所屬部門同仁請假 | 審核全體請假、維護國定假日 |
| **加班申請** | 提出申請（以半小時為單位）、查看個人核可時數 | 審核所屬部門同仁加班 | 審核全體加班、匯出報表 |
| **場地借用** | 預約場地、取消個人預約 | 預約場地、優先預約權限 | 預約、修改、強制釋放所有預約時段 |
| **員工資訊** | 查詢全公司通訊錄（唯讀） | 查詢全公司通訊錄（唯讀） | 員工帳號增修刪、部門設定、考勤時間與寬限期設定、國定假日增刪 |

### 3.1. 權限實作規範

* **`authenticate` middleware**：解析並驗證 `Authorization: Bearer <token>`，將 `{ id, role, department_id }` 掛載於 `req.user`。缺少或無效 token 一律回 **401**。
* **`authorize(...roles)` middleware**：角色不符一律回 **403**。
* **部門範圍檢查**：`manager` 對申請單的審核操作，必須額外驗證「申請人的 `department_id` 等於審核者的 `department_id`」，不符回 **403**。
* **禁止自審（admin 豁免）**：`manager` 不得審核自己送出的申請單，違反回 **403**；**`admin` 因系統為唯一管理者、無代理人可審核，豁免此限制**，可審核自己送出的申請（見 §3.2）。此規則不在原始需求中，但為基本內控要求。
* **唯一管理者**：`POST /api/users` 或 `PUT /api/users/:id` 若欲將角色設為 `admin`、且系統已存在其他 `admin`，一律回 **400**（`SINGLE_ADMIN_ONLY`）。
* **最後一位管理者保護**：`PUT /api/users/:id` 若目標使用者目前是 `admin`、變更後角色不再是 `admin`，且系統當下只剩這一位 `admin`，一律回 **400**（`LAST_ADMIN_PROTECTED`），角色不變更。避免管理者（含改自己）被降級後系統零管理者，導致連 `admin` 專屬功能（重置展示資料、改回角色）都無法執行的死局。此規則同樣不在原始需求中，但為基本內控要求。

### 3.2. 唯一管理者與 admin 自審豁免

本專案定位為單一管理者自行維運，不設代理人、不走多管理者互相制衡的科層設計（見 README「技術決策」）。因此：

* 系統同時只能存在一位 `admin`（§3.1 唯一管理者規則）。
* `admin` 送出的申請單沒有其他管理者可以審核，故豁免禁止自審限制；待審清單（`GET /*/pending`）對 `admin` 呼叫時**包含自己送出的申請**，否則自審豁免形同虛設（admin 永遠看不到自己的申請出現在清單裡）。
* `manager` 之上仍有 `admin` 可以處理，維持原本禁止自審規則不變。

---

## 4. 核心功能模組規格 (Feature Specifications)

### 4.1. 上下班打卡 (Attendance)
* **上班打卡 (Punch In)**：紀錄當前精準時間。系統比對「當日應到班時間」與「遲到寬限時間（分鐘）」，自動判定狀態為 `正常` 或 `遲到`；**非工作日（週末或國定假日）打卡一律判定為 `holiday_work`**，不適用遲到判定。
  * **判定邊界明確定義（v1.6 起以「分鐘」為粒度）**：設 `deadline = expected_start + grace_period_minutes`，打卡時間先截斷到分鐘再比較。`punch_in_time <= deadline` 判定為 `normal`；`punch_in_time > deadline` 判定為 `late`。（例：09:00 + 10 分 → 09:10:00 與 09:10:59 皆為 `normal`，09:11:00 為 `late`——v1.5 曾以秒為粒度比較，導致同一個「9 點 10 分」因秒數不同判成不同結果。）
  * **`expected_start`（當日應到班時間）**：預設等於「表定上班時間」；若當日有已核准請假從表定上班時間起連續涵蓋（例如上午請假 09:00–12:00），則往後推到請假結束時間，若剛好落在表定午休區間內再推到午休結束——半天假下午回來上班本就有一段午休銜接，不該被算成遲到。無請假時 `expected_start` 恆等於表定上班時間。
* **下班打卡 (Punch Out)**：紀錄下班時間，並自動計算當日實際工時，反映在生效出勤的 `work_hours`（`NUMERIC(5,2)`，四捨五入至小數點後兩位）。
  * **到班偏移量（v1.6 由單向延遲量改為雙向緩衝，見 README「彈性工時的工時與加班計算」有完整推導）**：正常工時結束時間、浮動午休窗、工時起算點三者共用同一個偏移量。錨點預設為 `expected_start`；若打卡時間已達「表定」午休開始，錨點改為 `max(expected_start, 表定午休結束)` 且下限收斂為 0（上午整段已經錯過，不算提早）。偏移量值域固定為 `[-grace_period_minutes, +grace_period_minutes]`：晚到為正值、午休與正常工時結束同步往後；早到為負值、同步往前。
  * **工時起算點（v1.6 新增）＝ `max(實際打卡時間, expected_start + 偏移量)`**：偏移量非負時恆等於實際打卡時間；只有「提早到班超過緩衝」時才墊高——提早超過緩衝的部分不計入工時（要認列請走加班申請）。例：緩衝 10 分鐘、08:48 上班／12:48 下班，起算點墊高到 08:50，工時為 3.00（不是把提早的 12 分鐘也算進去的 3.20）。
  * **正常工時結束時間 = min(封頂式, 累積式)**——這是 v1.5 對 v1.4 一個實測回報之 bug 的修正：v1.4 只有累積式、沒有封頂，會讓 09:23 上班／18:23 下班這種輕微遲到被完整計滿 8 小時，也會讓極晚到班的人正常工時算到半夜。
    1. **封頂式**：`表定下班時間 + 到班偏移量`（偏移量可為負）。這是實際生效上限：到班偏移最多只遞延或提前寬限分鐘數的正常工時。
    2. **累積式**：從「工時起算點」（非實際 `punch_in_time`，見上）起累積滿「表定工時 − 午休時長 − 當日已核准請假時數」，自動跳過浮動午休區間（偏移量同樣是到班偏移量）。用於下午已請假、提早離開的情境（例如下午已請假 5 小時、09:02 上班、12:02 下班，累積式正確給出 12:02，單靠封頂式算不出這件事）。
  * **秒數截斷**：工時計算前一律把打卡時間截斷到分鐘（去除秒與微秒），避免 09:02:40→12:02:10 這類秒數雜訊算出 2.99 小時而非直覺的 3.00 小時。
  * 扣除的午休時長依 `system_settings.lunch_start_time`／`lunch_end_time` 實際設定值計算（不硬編碼固定 1 小時，管理者調整午休時長會同步影響工時計算）；超過正常工時結束時間的部分不計入 `work_hours`，須另外送加班申請才算數。非工作日沒有正常工時上限，整段以實際打卡時間為起點、扣午休後的在班時間都待認列為加班（不套用提早緩衝墊高，見「工時起算點」）。
  * **加班認列起算點**：加班須與正常工時結束時間間隔至少 30 分鐘才能起算（政府規定的加班前休息）；非工作日打卡沒有這個 30 分鐘緩衝，從上班時間本身（截斷至分鐘）即視為待認列。
  * **下班打卡超過「正常工時結束時間 + 1 小時」（v1.6 由固定 19:00 改為隨當日正常工時結束時間浮動）**：先完成下班打卡（出勤紀錄須反映真實下班時間），再彈出對話框請員工說明這段時間是要算作「處理私人事務」還是要「申請加班」；選「處理私人事務」會把固定文字寫入當日出勤 `note` 欄位（見 §5），供人資列印出勤紀錄時查核；選「申請加班」會接著導向加班申請頁並預填起訖時間。此門檻與上述彈性起算點是兩個獨立機制，不隨考勤設定連動（純粹是「該不該跳出提醒」的產品決策，見 README）。
  * **早退判定**：下班打卡時間早於「正常工時結束時間 − 遲到寬限分鐘」即標記為早退；早退緩衝沿用同一組 `grace_period_minutes`，不新增獨立設定欄位。早退與遲到各自獨立判定（可同時「遲到」又「早退」）——v1.5 起兩者皆為讀取時於生效值上衍生的判定，不落地寫入 `attendances`（詳見 §5 資料表設計）。
  * **未打下班卡（衍生判定，v1.5 新增）**：有生效上班時間、無生效下班時間、且該日已早於今天時，讀取時衍生標記，同樣不新增欄位、不擴充 `status` 列舉值。狀態篩選「正常」（v1.6 修正）會排除同時符合早退或未打下班卡的日子，避免篩選結果與畫面上的異常徽章矛盾。
* **限制與防呆**：
  * 同一天同一使用者不可重複點擊同類型打卡，重複呼叫回 **409 Conflict**（**不得**回 500）。
  * 尚未上班打卡即呼叫下班打卡，回 **400 Bad Request**。
  * 打卡狀態即時反映於首頁儀表板。

### 4.1.1 曠職自動標記 (Absent Auto-Mark)
* 背景排程（伺服器啟動時執行一次，之後每 6 小時重跑）掃描每位使用者「到職日至昨天」、至多回溯 60 天的範圍：若某個工作日完全沒有任何出勤列，寫入一筆 `status='absent'` 的原始出勤紀錄（`punch_in_time`／`punch_out_time`／`work_hours` 皆為 `NULL`）。
* **v1.5 起不再檢查已核准請假／待審申請是否涵蓋整天**——`attendances` 只保存原始打卡事實，是否請假由讀取時另外 join 已核准請假判斷生效狀態（見 §4.2「出勤資料為純衍生模型」），本排程的職責單純化為「這個工作日完全沒有出勤列就補一筆 absent」，不論背後有沒有申請單、申請單是否已核准。
* 排程用單一 SQL 語句（`ON CONFLICT DO NOTHING`）一次處理全部使用者，具冪等性，重跑無害。

### 4.2. 補打卡申請 (Retroactive Punch)
* **申請填寫**：選擇補打卡日期、補打卡類型（`in` 上班卡 / `out` 下班卡 / `both` 上下班同時補）、指定修正時間與申請理由。
* **同日禁止重複申請**：同一使用者同一 `target_date` 若已存在 `pending` 或 `approved` 的補打卡申請，再次申請一律回 **409 Conflict**（`DUPLICATE_PUNCH_REQUEST`），不論類型是否相同。已被駁回的申請不算，可重新提出。
* **出勤資料為純衍生模型（v1.5 重大變更，取代 v1.0–v1.4 的覆蓋模型）**：`attendances` 只保存原始打卡事實，補打卡核准**不再覆寫**這張表。核准只更新申請單本身的狀態（`pending → approved`），出勤畫面看到的「生效」上下班時間／狀態／工時／早退，全部在讀取時 join 已核准補打卡（與已核准請假）即時算出：
  * `effective_punch_in_time` = 已核准補打卡的 `requested_in_time`，沒有則用原始 `punch_in_time`；下班時間同理。`type='in'` 的補單只補上班時間，讀取端天然只覆蓋那一側，原始欄位從未被寫入過任何東西，不需要 SQL 層的 `COALESCE` 去防止清空另一側。
  * `effective_status`／`effective_work_hours`／`effective_is_early_leave` 以生效後的上下班時間重新跑一次 §4.1 的判定規則。
  * `is_adjusted`：該日是否有已核准的補打卡或請假調整過生效值，供前端顯示「已異動」標示、供匯出報表區分「生效」與「原始」兩個版本。
  * 即使當天 `attendances` 完全沒有原始列（例如整天忘記打卡、直接核准「上下班都補」的申請），讀取時仍會正確合成生效值。
  * **為什麼從覆蓋模型改為純衍生**：覆蓋模型有四個持續累積的成本——① 每多一條寫入路徑就多一個「忘記同步覆蓋」的失敗模式（v1.4 半天假核准就曾發生這個問題）；② 考勤設定（上下班時間、寬限分鐘、午休）事後調整時，已覆蓋的歷史資料無法回溯重算；③ 撤銷一筆核准需要「反向覆蓋」，但原始值早已被覆蓋掉、遺失了；④「匯出原始出勤資料」在覆蓋模型下必須另外加一層備份欄位模擬原始值（v1.4 的 `original_punch_in_time`／`original_punch_out_time`），且 `status`／`work_hours` 從未真正保存原始版本，先天不完整。純衍生模型讓 `attendances` 永遠是「發生過的原始事實」，生效值永遠是「基於目前所有已核准申請單重新計算」的結果，兩者職責分開且天然可回溯、可重算。
  * **代價（誠實記錄）**：分頁必須從 SQL 移到應用層；SQL 無法直接 `WHERE status = 'late'` 篩選生效狀態，篩選改在應用層對解析後的結果做。以目前資料量體（每人每月約 22 個工作日）皆無效能疑慮。

### 4.3. 請假與加班審核模組 (Leave & Overtime)
* **請假申請**：支援事假、病假、特別休假、公假。具備「開始時間」與「結束時間」，自動扣除週末**與國定假日**並計算請假總時數。
  * **時數計算演算法（v1.6 起工作時間窗套用緩衝）**：將請假區間依日切分，僅計入週一至週五且不在 `holidays` 表中的日期；每個工作日計算該日「工作時間窗」與請假區間的**交集長度**——工作時間窗為 `[work_start_time − grace_period_minutes, lunch_start_time]` 與 `[lunch_end_time, work_end_time + grace_period_minutes]` 兩段（午休本身固定、不套用緩衝，也不隨打卡時間浮動，因為請假通常事前申請，當天沒有打卡時間可據以浮動）。緩衝只套用在整個請假區間**真正的頭尾兩端**，多天請假中間與非邊界側維持表定時間，避免像「週五 09:00 到週一 18:00」這種剛好卡在整點的請假被誤多算 20 分鐘。禁止使用「總時數 ÷ 24 × 8」這類近似算法。（例：緩衝 10 分鐘、11:56 上班／17:56 下班的人請假 08:56–11:56 應為完整 3.00 小時，若窗口卡死在表定 09:00 會少算 4 分鐘。）
  * **核准不覆寫出勤紀錄（v1.5 變更）**：與補打卡申請相同（見 §4.2），請假核准只更新申請單本身的狀態；整天請假、半天假等部分時段請假對出勤的影響，一律由讀取時 join 已核准請假即時計算，不再需要在核准當下「回頭修正當天已存在的出勤紀錄」——沒有需要修正的既有紀錄可言，生效值每次讀取都是重新算出來的。
* **加班申請**：填寫加班起始與結束時段、加班事由。
  * **時數計算（v1.5 變更，取代 v1.0–v1.4 的整點／半點對齊限制；v1.6 新增午休扣除）**：不限制起訖時間須對齊整點／半點；時數改為區間長度扣除與表定午休重疊的部分後，以**30 分鐘為單位無條件捨去**（例：18:40–21:10 共 150 分鐘 → 2.5 小時；不足 30 分鐘的零頭不計入，捨去後為 0 回 **400** `OVERTIME_TOO_SHORT`）。假日出勤橫跨表定午休的加班申請（例：08:56–13:00）會先扣除午休重疊的部分，不會把休息時間算成加班；午休固定不浮動，也刻意不扣除週末，與請假時數計算規則各自獨立。
  * **起算點防呆（v1.5 新增）**：
    1. 當天若有待審核的請假或補打卡申請，須先完成審核才能申請加班（`PENDING_REQUEST_BLOCKS_OVERTIME`）——當天正常工時尚未確定，不能讓加班蓋在一個可能還會變動的基準上。
    2. 起始時間不得早於當天生效出勤算出的「加班認列起算點」（見 §4.1），否則回 **400** `OVERTIME_STARTS_TOO_EARLY`，並於錯誤訊息附上最早可申請時間。完全沒有出勤紀錄的日子不受此限制（可能是主管補登，或該日尚未有任何紀錄）。非工作日的起算點同樣先截斷至分鐘（v1.6 修正，原本未截斷會導致假日打卡帶秒數時，申請剛好等於截斷後起算點的加班反而被自己的防呆擋下）。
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

### 4.5. 假別配額 (Leave Quota)
* 提供 `GET /api/leave-quota/me`，回傳當前使用者四種假別各自的配額／已用／剩餘時數與計算週期。純查詢、不落地儲存（配額為純函式即時算出，不新增資料表），任何角色皆可查詢自己的配額。
* **特別休假**：依勞基法第 38 條、以**到職週年制**計算（每次到職週年重新起算一個 12 個月區間）：

  | 年資 | 天數 |
  | :--- | :--- |
  | 滿 6 個月未滿 1 年 | 3 天 |
  | 滿 1 年未滿 2 年 | 7 天 |
  | 滿 2 年未滿 3 年 | 10 天 |
  | 滿 3 年未滿 5 年 | 每年 14 天 |
  | 滿 5 年未滿 10 年 | 每年 15 天 |
  | 滿 10 年以上 | 每滿 1 年加 1 天，加至 30 天為止（滿 10 年整仍為 15 天，第 11 年起才 +1） |

* **事假／病假／公假**：以**曆年制**（每年 1/1 歸零）計算，事假上限 14 天／年、病假上限 30 天／年、公假不設固定上限（僅登記已使用時數，不顯示剩餘量）。
* **天數換算小時**：`1 天 = system_settings 表定工時 − 1 小時午休`（預設 8 小時），跟著考勤設定連動，不寫死 8。
* **已使用時數**：`SUM(leave_requests.hours WHERE leave_type=? AND status='approved' AND start_time 落在該假別當前計算週期內)`。

### 4.6. 國定假日管理 (Holidays)
* `holidays` 表（`holiday_date` PRIMARY KEY, `name`）由 `admin` 透過 `POST /api/holidays`／`DELETE /api/holidays/:date` 維護，`GET /api/holidays` 任何角色皆可查詢（首頁與假別頁需要顯示行事曆）。
* 新增重複日期回 **409**；刪除不存在的日期回 **404**。
* 種子資料僅預先寫入 2026 年的政府行政機關辦公日曆表（元旦、春節、和平紀念日、兒童節、民族掃墓節、勞動節、端午節、中秋節、教師節、國慶日、台灣光復暨金門古寧頭大捷紀念日、行憲紀念日），之後年度由 `admin` 手動維護——政府年度公告本就需每年更新，寫死在程式碼裡反而是更大的技術債，不做自動抓取（沒有穩定官方 API）。

### 4.7. 員工資訊 (Employee Directory)
* `GET /api/users` 開放**任何已登入角色**查詢全公司清單（不再依 `manager` 部門限縮），用途是通訊錄（含分機號碼），支援 `department_id` 篩選參數；建立、修改、刪除仍僅限 `admin`。
* `users` 新增 `extension_number`（分機，可為 `NULL`）與 `hire_date`（到職日）欄位。建立員工表單**不提供**這兩個欄位（`hire_date` 由後端自動帶入 `CURRENT_DATE`，避免誤植），僅編輯表單開放填寫／調整（因應回任員工等到職日非當天的情境）。
* 原本 `manager` 專屬的「部門成員」唯讀頁面已由本頁取代並移除，前端新增部門與職位（角色）篩選下拉選單。

---

## 5. 資料庫模型設計 (PostgreSQL Schema)

* **`departments`**：`id`, `name`, `manager_id`, `created_at`, `updated_at`
* **`users`**：`id`, `name`, `email` (UNIQUE), `password_hash`, `role` (admin / manager / employee), `department_id`, `is_first_login` (BOOLEAN, default true), `hire_date` (DATE, default `CURRENT_DATE`), `extension_number` (VARCHAR(20), nullable), `created_at`, `updated_at`
* **`system_settings`**：`id`, `work_start_time` (TIME, e.g. "09:00"), `work_end_time` (TIME, e.g. "18:00"), `grace_period_minutes` (INT, e.g. 10), `lunch_start_time` (TIME, e.g. "12:00"), `lunch_end_time` (TIME, e.g. "13:00"), `updated_at`（午休時間欄位自 v1.3 即存在，v1.5 起開放透過 `PUT /settings` 修改，並驗證 `上班 < 午休開始 < 午休結束 < 下班`）
* **`attendances`**：`id`, `user_id`, `punch_date` (DATE), `punch_in_time`, `punch_out_time`, `status` (normal / late / absent / holiday_work / on_leave), `work_hours` (NUMERIC(5,2)), `is_early_leave` (BOOLEAN, default false), `note` (TEXT, nullable), `created_at`, `updated_at`, **CONSTRAINT: UNIQUE(user_id, punch_date)**
  * **v1.5 起這張表只保存原始打卡事實**（見 §4.2「出勤資料為純衍生模型」）：`punch_in_time`／`punch_out_time`／`status`／`work_hours`／`is_early_leave` 一律是「當天實際發生的原始事件」，補打卡與請假核准都不再覆寫這裡。v1.4 曾新增 `original_punch_in_time`／`original_punch_out_time` 兩欄想在覆蓋模型下保留原始值，v1.5 移除這兩欄（見 migration `008_attendance_raw_only.sql`）——既然原表就是原始值，不再需要一份備份。
  * **`note`（v1.6 新增，migration `009_attendance_note.sql`）**：晚下班提示彈窗選擇「算作處理私人事務」時，由伺服器寫入固定文字（`POST /api/attendance/today/note`，不接受前端傳入內容），供人資列印出勤紀錄時查核當天留那麼晚的原因；核准補打卡的寫入路徑不觸碰此欄位，既有備註不會被覆寫。
  * **生效值（`effective_*`）不落地儲存**，由 `app/services/attendance_effective.py` 於讀取時 join `punch_requests`／`leave_requests` 即時算出，回傳欄位包含 `effective_punch_in_time`、`effective_punch_out_time`、`effective_status`、`effective_work_hours`、`effective_is_early_leave`、`is_adjusted`、`is_missing_punch_out`、`has_changes`（v1.6 新增：當天是否存在任何狀態——不論待審核、已核准、已駁回——的補打卡或請假申請，與 `is_adjusted` 語意不同，後者只在已核准且真的改動生效值時才為真）。
* **`punch_requests`**：`id`, `user_id`, `target_date` (DATE), `type` (in/out/both), `requested_in_time`, `requested_out_time`, `reason`, `status`, `reviewer_id`, `review_note`, `reviewed_at`, `created_at`
* **`leave_requests`**：`id`, `user_id`, `leave_type`, `start_time`, `end_time`, `hours`, `reason`, `status`, `reviewer_id`, `review_note`, `reviewed_at`, `created_at`
* **`overtime_requests`**：`id`, `user_id`, `start_time`, `end_time`, `hours`, `reason`, `status`, `reviewer_id`, `review_note`, `reviewed_at`, `created_at`
* **`rooms`**：`id`, `name`, `capacity`, `location_info`, `created_at`
* **`room_bookings`**：`id`, `room_id`, `user_id`, `title`, `start_time`, `end_time`, `status` (confirmed / cancelled), `created_at`, `updated_at`
* **`holidays`**：`holiday_date` (DATE, PRIMARY KEY), `name`, `created_at`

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
     訪客（見 `backend/app/jobs/demo_auto_reset.py`）。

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
| 後端整合 | pytest + httpx.AsyncClient + 真實 Postgres | API 契約、RBAC、SQL 正確性、錯誤碼。**本專案的主力防線** |
| 前端元件 | Vitest + React Testing Library | 表單驗證、冷啟動橫幅、時間軸衝突渲染、一鍵登入按鈕 |
| 端到端 | Playwright | §9.2 三大驗收情境，跨模組真實流程 |

**不使用 mock 資料庫**：後端測試一律打真實 Postgres。本專案的風險集中在 SQL 行為本身（UNIQUE 衝突、UPSERT 覆蓋語意、排除約束、時區轉換），mock 掉資料庫等於把要測的東西測掉了。

### 9.2. 端到端驗收情境（原 Phase 4，須由 Playwright 自動化）
1. **首次登入改密碼**：以 admin 建立的一個全新員工帳號登入（展示帳號固定 `is_first_login=false` 且密碼不可變更，不適用此情境）→ 被強制導向改密碼頁 → 完成修改 → 進入 Dashboard → 登出 → 可用新密碼再次登入。
2. **補打卡生效**：員工對「已有出勤紀錄的日期」送出補打卡 → 主管核准 → 員工端出勤紀錄的生效狀態（`effective_status`）隨之更新、顯示「已異動」標示，原始出勤事實不變，且**全程無 500**。
3. **會議室重疊防擋**：於時間軸建立一筆預約 → 再送出重疊時段 → 收到 409 並顯示衝突時段與預約人姓名。

### 9.3. 必測邊界清單
* **遲到判定**：09:00 + 寬限 10 分 → `08:59:00` 為 `normal`、`09:10:00` 為 `normal`、`09:10:59` 仍為 `normal`（v1.6 起判定粒度為分鐘，同一分鐘內不因秒數不同而異）、`09:11:00` 為 `late`。
* **場地重疊六種拓撲**（既有 09:00–11:00）：完全相同 / 被包含 / 包含既有 / 前緣搭到 / 後緣搭到 → 皆 **409**；**首尾相接（11:00–12:00）→ 201 必須放行**。
* **併發預約**：`Promise.all` 同時送出兩筆相同時段 → 恰好一筆 201、一筆 409。
* **補打卡 `type='in'`**：核准後該日原有的下班時間須保留在生效值裡（v1.5 起於讀取端合併，見 `attendance_effective.py`，不再是 SQL 層的 `COALESCE`）。
* **請假時數**：跨週末的申請（週五 ~ 週一）須正確排除週六、週日。
* **權限**：employee 打 admin 端點 403；manager 審跨部門單 403；任何人審自己的單 403。
* **登入安全**：帳號不存在與密碼錯誤須回傳**相同**的 401 訊息，不得洩漏帳號是否存在。

### 9.4. CI (GitHub Actions)
push / PR 觸發：`services: postgres:16` → migration + seed → 後端 pytest → 前端 Vitest → build → Playwright。失敗時以 `actions/upload-artifact` 上傳 Playwright 的截圖與 trace。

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

## 附錄 B：v1.2 修訂對照表

| 節次 | v1.1 原內容 | v1.2 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| §3 | 「系統管理者：設定假別與配額」 | 改為「維護國定假日」；配額改為勞基法公式即時計算 | 原始需求只提配額概念未定規則，改用法定公式避免每個 admin 自訂出不一致的基準 |
| §3.1 / §3.2 | 「任何角色（含 admin）皆不得審核自己送出的申請單」 | **admin 豁免**禁止自審，`manager` 維持原規則 | 系統改為唯一管理者、無代理人可審核 admin 自己的申請 |
| §3.1 | 無 | 新增**唯一管理者**規則（`SINGLE_ADMIN_ONLY`） | 刻意的單一管理者營運設計，見 README「技術決策」 |
| §4.1 | `work_hours` 為單純 `punch_out - punch_in` | 改為彈性工時計算：扣 1 小時午休、正常工時上限、非工作日識別 | 原始需求只要求「自動計算工時」，未定義午休扣除與加班認列規則 |
| §4.1.1 | 無 | 新增**曠職自動標記**排程 | 原本 `absent` 僅為狀態值，沒有寫入機制，出勤紀錄不完整（見已知範圍限制原文） |
| §4.2 | 無同日重複限制 | 新增**同日禁止重複補打卡申請** | 避免「先申請不上下班卡、又申請補上班卡」互相打架 |
| §4.3 | 請假僅排除週末 | 額外排除 `holidays` 表的國定假日 | 國定假日本就不用上班，不該被計入請假時數 |
| §4.3 | 加班無granularity限制 | 加班**以半小時為單位** | 對齊常見企業加班申請慣例 |
| §4.5 | 無 | 新增**假別配額**章節 | 原本刻意不實作，現以純函式規則補上 |
| §4.6 | 無 | 新增**國定假日管理**章節 | 支援工作日判定、請假計算、曠職標記的行事曆基礎 |
| §4.7 | 「員工管理」admin-only | 改為**員工資訊**，全員可查（唯讀），新增分機／到職日欄位 | 通訊錄用途，manager 專屬的部門成員頁一併整合移除 |
| §5 | `users` 無到職日／分機 | 新增 `hire_date`、`extension_number` | 支援特休年資計算與通訊錄查詢 |
| §5 | `attendances.status` 三值 | 新增 `holiday_work` 第四值 | 區分「非工作日出勤」與一般 normal/late，出勤紀錄需要能呈現這個狀態 |
| §5 | 無 `holidays` 表 | 新增 `holidays` 表 | 國定假日管理的資料基礎 |

## 附錄 C：v1.3 修訂對照表

### Part 1：後端全面轉譯（Node.js/Express → Python/FastAPI）

| 節次 | v1.2 原內容 | v1.3 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| §2.2 | Node.js 18 + Express 5 | Python 3.12 + FastAPI，皆為 raw SQL（`pg` → `asyncpg`）不使用 ORM | 依委託方指示整體轉譯技術棧，API 契約（路徑／方法／請求回應格式／狀態碼）逐一比對維持不變，前端與 Playwright e2e 皆未因此改動 |
| §2.2 | `zod` schema 驗證 | 手刻驗證函式（`app/schemas/*.py`），沿用相同的中文錯誤訊息與 `code` | 對齊 zod 的 `safeParse` 慣例但不引入額外相依 |
| §2.2 | `jsonwebtoken` | `PyJWT` | 對應套件；`iat` 驗證需明確關閉（`verify_iat: False`）以對齊 `jsonwebtoken` 預設行為，且虛擬時鐘可能把時間往回撥，不能因 `iat` 驗證讓既有 token 失效 |
| §2.2 | `nodemailer`（容錯：寄信失敗不影響主流程） | `aiosmtplib`，保留相同容錯語意 | 行為必須與 v1.2 完全一致 |
| §2.2 | `pino` | `structlog` | 對應套件 |
| §2.2 | 無 | 全域 patch `datetime` 的 JSON 序列化，輸出格式對齊 Node `Date.toISOString()`（`.sssZ`） | FastAPI 預設輸出 `+00:00` 而非 `Z`，前端與既有測試斷言的字串格式需保持一致 |
| §5 | `pg` 的 `NUMERIC` 型別預設解碼行為 | asyncpg 的 `NUMERIC` codec 改解碼為 Python `str` | `pg` 驅動預設把 NUMERIC 讀成固定小數位的字串（如 `"8.00"`），若解成 `float`／`Decimal` 會讓既有斷言與前端顯示格式跑掉 |
| §9 | Vitest + Supertest | pytest + `httpx.AsyncClient`（`ASGITransport`） | 對應測試框架，涵蓋 §9.3 全部必測邊界，一項不漏 |

### 批次一：純 UI／文案（對照 3.1 節編號 1–9）

| # | v1.2 原內容 | v1.3 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 1 | 登入頁無法查看專案說明 | 新增「查看專案說明」按鈕開啟頁內模態框，README 以 `?raw` 匯入渲染 | 求職作品集需要讓瀏覽者快速理解專案背景，且不得用 `dangerouslySetInnerHTML`（見 §2.4） |
| 2 | 異常通知（曠職／待補打卡）不帶日期 | 通知連結帶 `?date=` 查詢參數，補打卡／請假表單以 `useSearchParams()` 預填 | 使用者點通知後仍要手動選日期，體驗不連貫 |
| 3 | 遲到紀錄僅顯示筆數 | 比照曠職改成列出每一筆遲到日期 | 筆數本身不可操作，看不出是哪幾天 |
| 4 | 假別配額列表顯示「公假」列 | 過濾掉 `leave_type === '公假'` 的列 | 公假無配額概念（不佔個人假別額度），列出來會誤導使用者 |
| 5 | 待審件文案不明確 | 改為「已申請，待審核」 | 原文案未清楚表達目前狀態 |
| 6 | 特別休假申請理由為必填 | 特別休假理由改為選填（其餘假別仍必填） | 特休是員工自身權益假別，不若病假／事假需要理由佐證 |
| 7 | 請假表單需手動輸入起訖時間 | 新增「整天」勾選，勾選後自動帶入當日表定上下班時間 | 多數請假是請一整天，逐一輸入時間不必要地繁瑣 |
| 8 | 使用者角色下拉選單含「admin」 | 拆出 `SELECTABLE_ROLES`（不含 admin），admin 帳號列表不顯示編輯／刪除按鈕 | 系統為唯一管理者設計，UI 不該讓人誤以為能新增/改成第二個 admin；後端 `SINGLE_ADMIN_ONLY`／`LAST_ADMIN_PROTECTED` 防線不變，UI 隱藏只是體驗優化 |
| 9 | 申請單狀態欄僅顯示現況 | 可展開顯示審核軌跡（審核人、審核時間、審核備註） | 使用者想知道「誰、何時、為何」審核了自己的申請 |

### 批次二：Bug 修正（對照 3.2 節編號 10–15）

| # | v1.2 原內容 | v1.3 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 10 | 員工登入後「員工資訊」頁面空白 | `UserManagementPage.jsx` 改用 `Promise.allSettled` 並補上 `.catch` | 根因非 RBAC：`GET /departments` 對 employee 回 403，`Promise.all` 整包 reject 導致 `users` 永遠是空陣列且靜默失敗 |
| 11 | 請假時數計算未扣除午休 | `calculate_leave_hours()` 改為 `[work_start, lunch_start]` 與 `[lunch_end, work_end]` 兩段交集分別相加 | 原本整段直接相減，午休時間被誤計入請假時數 |
| 12 | 請假核准後出勤紀錄不受影響 | 新增 `leave_request.py::on_approve()`，核准後對涵蓋的每個整天工作日 UPSERT `attendances`（`status='on_leave'`） | 請假核准後查出勤紀錄看不出那天請假了，兩份資料互不同步 |
| 13 | 種子資料的申請單日期用「往前數 N 天」 | 改用「往前／往後數第 N 個工作日」（排除週末與國定假日） | 固定天數往回推算，剛好落在假日時展示資料會很奇怪（如補打卡目標日是週日） |
| 14 | 展示帳號快速登入時瀏覽器彈出「記住密碼」 | 快速登入改用程式化提交、不經瀏覽器原生表單事件；一般手動登入表單維持不變 | 展示帳號密碼被瀏覽器記住並提示，會讓多人共用展示站的下一位訪客看到上一位的密碼提示 |
| 15 | 加班申請無最短時數限制 | 新增 0.5 小時（30 分鐘）門檻，低於門檻回 400（`OVERTIME_TOO_SHORT`） | 對齊常見企業加班申請慣例，避免出現「加班 5 分鐘」這類無意義紀錄 |

### 批次三：業務邏輯與新功能（對照 3.3 節編號 16–22）

| # | v1.2 原內容 | v1.3 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 16 | 午休為固定區間（表定 12:00–13:00），與到班時間無關 | 出勤工時計算改用**浮動午休**：偏移量 = 實際到班時間 − 表定上班時間（提早到班不往前推） | 準時或提早到班時與原算法結果相同（可證明代數等價），但遲到時原算法會錯誤地把午休算在「還沒到班」的時段，本次修正才是遲到情境下的正確扣除。請假時數計算（§4.3）刻意維持固定午休——請假沒有實際到班時間可供浮動，兩者差異是刻意設計非不一致 |
| 17 | 無資料庫結構檢視功能 | 新增 `GET /api/admin/schema`（admin-only）與前端「資料庫結構」頁，讀 `information_schema` 呈現白名單資料表的欄位／型別／鍵值關聯 | 求職作品集展示用途，唯讀且限制在業務資料表白名單內（`demo_clock` 等內部表不外露） |
| 18 | 出勤紀錄看不出「這筆是被哪張申請單改的」 | 新增 `GET /api/attendance/changes`，將 `punch_requests`／`leave_requests` `UNION ALL` 成統一時間軸 | 決策 A：不新增稽核表——目前沒有、也不會有繞過申請單的直接覆蓋路徑，每筆出勤異動都能從申請表以 `(user_id, 日期)` 完整回推，稽核表只是衍生資料的重複儲存，多一條「寫入路徑漏寫」的失敗模式。**若未來新增 admin 直接覆蓋出勤的功能，屆時必須改採獨立稽核表方案**，因為直接覆蓋的前後值將無法從任何申請表回推 |
| 19 | 系統時間一律為伺服器真實時間 | 新增可調的展示用**虛擬時鐘**（`demo_clock` 表存 `real_anchor`／`virtual_anchor`，`get_virtual_now() = clamp(真實現在 + offset, 2026-08-24~08-31)`），全面取代打卡時間戳、申請單 `created_at`、審核 `reviewed_at`、曠職自動標記「今天」等所有業務時間來源；新增 `GET`／`PUT /api/demo/clock`（任何登入角色皆可調整）與前端時鐘控制元件 | 公開展示環境無法要求訪客「假裝現在是哪一天」，虛擬時鐘讓所有人在同一套固定的展示劇本（8/24–8/31）內體驗完整的請假／補打卡／假日流程，且範圍 clamp 避免訪客把時間調到系統設計外的日期。展示資料自動重置（`demo_auto_reset.py`）的閒置計時器**刻意維持使用真實時間**而非虛擬時間——虛擬時間一旦到達 clamp 上限就不再前進，若閒置判斷也用虛擬時間，重置機制會直接失效 |
| 20 | 出勤紀錄僅有近兩週示範資料 | 新增 `backfill_history.py`，併入 `demo_seed.py` 流程，回填 2026-05-01~08-23 的歷史出勤（`normal` 85%／`late` 8%／`absent` 2%／已核准請假 5%，固定亂數種子 `random.Random(42)`） | 近兩週資料不足以展示「全公司出勤總覽」等月度報表功能；固定種子確保每次展示重置後歷史資料的樣貌一致，不會忽多忽少 |
| 21 | 無資料匯出功能 | 新增 `POST /api/exports/{kind}`（`employees`／`attendance`／`room-bookings`），支援欄位勾選與篩選，預設回 JSON 預覽，`?format=xlsx` 回檔案下載 | 決策 B：僅提供 `.xlsx` 不做 PDF——PDF 產生器（ReportLab／WeasyPrint／fpdf2）皆無內建 CJK 字型，正式環境的 Python 容器也未預裝中文字型，貿然實作會讓報表變成方塊字；`openpyxl` 對中文零字型相依，且欄位增減在試算表裡是原生語意。manager 匯出時，`department_id` 篩選在 service 層強制覆蓋為自己所屬部門，不信任前端傳來的值 |
| 22 | `users` 無員工編號欄位 | 新增 `employee_no`（格式 `EMP<年份><序號 3 碼>`），於 `create_user()` 內與 `INSERT` 同一交易用 `nextval('employee_no_seq')` 產生，不接受前端傳入 | 員工編號是常見 HR 系統的識別欄位；序號用資料庫序列在同一交易內產生，避免併發新增使用者時序號重複或跳號。年份採展示虛擬時鐘的「現在」年份，與批次三 #19 的「全面覆蓋現在時間」原則一致 |

## 附錄 D：v1.4 修訂對照表

使用者實機測試後回報的缺陷與待補功能，依模組分 5 批（A–E）完成，對照下表原始需求編號。

### 批 A：資料庫結構與 Mock Data（對應需求六）

| # | v1.3 原內容 | v1.4 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 六.1 | 資料庫結構頁僅顯示欄位定義，無資料內容 | 新增 `GET /api/admin/schema/{table}/rows`（白名單防注入、`users.password_hash` 遮蔽），前端改為「資料內容」／「結構定義」雙檢視切換，**預設顯示資料內容**（最新 20 筆、不分頁） | 使用者實測回報：想先看資料本身，而不是先看 schema 定義；頁面同時更名「資料庫管理」 |
| 六.2 | 管理者帳號無歷史出勤紀錄 | `backfill_history.py` 回填範圍不再排除 `admin` 角色 | 管理者帳號也該有完整歷史資料可供展示，原本的角色過濾是遺漏 |
| 六.3 | 8/12 已核准補卡缺審核者／審核時間；8/17 待審核補上班卡當日卻已有正常打卡紀錄 | 種子資料同步修正：8/12 補上 `reviewer_id`／`review_note`／`reviewed_at` 並將出勤覆蓋為與核准內容一致；8/17 移除當日不該存在的上班打卡，狀態改為 `absent` | 已核准的申請單不可能沒有審核者；待審核的補卡意味著當天忘了打卡，不該同時存在正常打卡紀錄——兩者都是種子資料本身的邏輯矛盾，不是程式邏輯錯誤 |

### 批 B：出勤工時演算法（對應需求五.3、五.4）

| # | v1.3 原內容 | v1.4 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 五.4 | 遲到判定與浮動午休皆以「表定上班時間」為基準，未考慮當日已核准請假 | 新增 `expected_start`（當日應到班時間）概念：無請假時等於表定上班時間；有請假從一早連續涵蓋時，往後推到請假結束（落在午休內再推到午休結束）。`judge_status()`／浮動午休偏移量／`_daily_target()` 三處改以此為基準，並從當日應工作時數扣除已核准請假時數 | 上午請假 3 小時、下午 13:06 到班的情境下，舊邏輯仍以表定 09:00 為基準，誤判遲到且工時多扣一次午休；新邏輯正確判定為 `normal`、工時 5 小時（見 §4.1、§4.3） |
| 五.4 | `_daily_target()` 固定扣除 1 小時午休，未跟隨 `lunch_start_time`／`lunch_end_time` 設定值 | 改用實際配置的午休時長 | 管理者調整午休時長時，工時計算應同步反映，不應與浮動午休扣除量的基準不一致 |
| 五.3 | 無早退狀態判定 | 新增 `attendances.is_early_leave` 獨立布林欄位；下班打卡時間早於「正常工時結束時間 − 遲到寬限分鐘」即標記 | 早退獨立於 `status`（可同時遲到又早退），不擴充 `status` 列舉值以免資訊互相蓋掉 |
| 五.4 | 半天假核准後不觸碰當天出勤，即便已有打卡紀錄 | 若當天已有打卡紀錄，核准後重新計算 `status`／`work_hours`／`is_early_leave` 並覆蓋 | 「先打卡被判遲到、事後補請假核准」的狀態必須能被修正，否則使用者永遠看到錯誤判定 |

### 批 C：打卡互動與虛擬時鐘（對應需求四、五.1、五.2）

| # | v1.3 原內容 | v1.4 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 五.1 | 延遲下班彈窗以瀏覽器真實時間判斷是否超過 19:00 | 改為「先完成下班打卡、再依後端回傳的 `punch_out_time`（虛擬時鐘）判斷」 | 展示虛擬時鐘撥到 21:00 時，瀏覽器真實時間通常還沒到 19 點，彈窗永遠不會跳出來 |
| 五.2 | 展示時鐘套用後，前端仍持有切換前的打卡狀態，切到隔日後無法再次打卡 | `handleApply()` 套用成功後改為整頁重新載入 | 畫面上多數元件只在掛載時抓一次資料，時鐘一經調整就會跟新值脫節 |
| 四.1 | 首頁遲到清單僅列出日期，無補單入口 | 比照曠職清單補上「補打卡」「請假」連結與「已申請，待審核」狀態 | 遲到與曠職一樣都需要補送申請覆蓋，入口應一致 |
| 四.2 | 待審核的補打卡／請假／加班申請不會即時顯示在首頁 | 新增「申請中」區塊，即時列出三種申請單的待審核項目 | 使用者送出申請後應能立即在首頁確認送出成功、目前待審 |
| （附帶） | 首頁「本月出勤總覽」用瀏覽器真實時間計算月份區間 | 改用新增的 `useVirtualNow()` hook | 展示時鐘撥到別的月份時，用真實時間算出的月份區間會抓不到任何資料 |

### 批 D：匯出與權限（對應需求一、二.1、二.2）

| # | v1.3 原內容 | v1.4 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 一.1 | 部門下拉提示文字「部門（留空＝全公司）」 | 改為「部門」 | 下拉選單本身已有「全公司」選項，不需要額外提示留空的意義 |
| 一.2 | 出勤匯出僅能依部門篩選，無法指定單一員工；匯出欄位無員工編號 | 新增員工下拉篩選（`user_id`，schema／repository 早已支援，僅前端從未送出）；欄位新增「員工編號」 | 常見 HR 報表需求：只匯出特定員工的出勤紀錄 |
| 一.3 | 出勤匯出僅能取得補打卡覆蓋後的修正紀錄 | 新增「匯出原始出勤資料」勾選；勾選後「上班時間」「下班時間」改讀 `original_punch_in_time`／`original_punch_out_time` | 原始打卡時間有留存需求（見批 B 的欄位新增），匯出模組應能選擇呈現哪一個版本；`狀態`／`工時` 無原始版本可還原，維持修正後結果 |
| 一.4 | 場地借用匯出無部門欄位 | 新增「部門」欄位（借用人所屬部門） | 場地使用情況常需要依部門統計 |
| 二.1 | 主管匯出場地借用與出勤／員工資訊一律限縮所屬部門；沒有部門的主管（`department_id IS NULL`）被當成「不限部門」放行成全公司範圍 | 場地借用不再受部門限制（可匯出全公司）；員工資訊／出勤紀錄維持限縮，且沒有部門的主管直接回 403；主管指定 `user_id` 篩選出勤時，該員工須屬於自己部門，否則回 403 | 場地是公司共用資源，不像出勤／員工資訊涉及部門隱私範圍；`department_id IS NULL` 被當成「不限部門」是既有安全漏洞，一併修正 |
| 二.2 | 員工資訊頁部門篩選僅 admin／manager 可見（`GET /departments` 對 employee 回 403） | employee 角色改從已載入的 `users` 陣列推導部門選項，不需要放寬 API 權限 | 部門資料本來就在員工清單裡（後端 join 已附帶部門名稱），不需要為輔助篩選功能多開一支權限 |

### 批 E：UI 篩選與異動顯示（對應需求三）

| # | v1.3 原內容 | v1.4 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| 三.1 | 全公司出勤頁的使用者／部門篩選為手動輸入數字 ID | 改為下拉選單，資料來源與員工資訊頁／匯出報表頁共用同一組 API | 手動輸入 ID 容易輸入不存在的值，且使用者不知道自己該填哪個數字 |
| 三.2 | 展示時鐘「套用」按鈕為透明外框樣式，辨識度低 | 改為實心高對比樣式（`bg-accent-500`／`text-surface-950`），輸入框加時鐘圖示與 `[color-scheme:dark]` | 沿用 `ExportPage.jsx`／`DemoResetButton.jsx` 既有的高對比慣例，提升可用性 |
| 三.3 | 異動記錄的請假時段僅顯示日期（如「2026/08/10 到 2026/08/10」看不出實際時段） | `find_changes()` UNION 查詢補回請假的原始 `start_time`／`end_time`；前端改顯示實際時間區間與時數（同日：`09:00 - 12:00（共 3 小時）`；跨日：`08/10 09:00 ~ 08/12 18:00（共 24 小時）`） | 只有日期看不出半天假的實際時段，使用者需要知道確切的請假起訖時間 |
| （附帶） | `TodayStatusCard` 缺少 `on_leave` 狀態標籤（直接印出原始字串） | 補上 `on_leave` → 「請假」的標籤與樣式 | 與 `AttendanceTable.jsx` 既有的標籤對照表保持一致 |
| （附帶） | 早退（`is_early_leave`，見批 B）尚未在畫面上呈現 | `AttendanceTable.jsx`／`TodayStatusCard.jsx` 的狀態欄新增「早退」徽章，與 `status` 徽章並列 | 後端已判定早退，前端需要對應呈現 |

## 附錄 E：v1.5 修訂對照表

使用者實機測試後回報 v1.4 的工時計算 bug 與資料模型設計問題，依範圍分 6 批（0、A–F）完成。核心改動是出勤資料模型從「核准時覆蓋」改為「讀取時衍生」，以及工時封頂規則的修正。

### 批 0：測試基礎建設修正（不對應原始需求編號）

| # | v1.4 原內容 | v1.5 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （前置） | 跑測試前須手動對測試資料庫執行 `DROP SCHEMA public CASCADE`，否則獨立重跑 pytest 可能整批報錯或卡死（見附錄 D 批 C 遺留的已知問題） | `tests/helpers/db.py::_ensure_migrated()` 自行在套用 migration 前重建 schema，不再依賴人工步驟；新增 `pytest-timeout` 逾時保護 | 「記得先手動執行」本身就是問題——正確性繫於每次呼叫前有沒有人記得，這次批 B 的 migration 又新增了一個不冪等的風險點，必須先根治這個結構性問題 |

### 批 A：出勤工時演算法重訂（對應「工時計算」相關回報）

| # | v1.4 原內容 | v1.5 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （工時封頂） | 正常工時結束時間從實際 `punch_in_time` 累積滿應工時，沒有任何上限 | 改為 `min(封頂式, 累積式)`：封頂式 = 表定下班時間 + `min(到班延遲量, grace_period_minutes)` | 實測：09:23 上班／18:23 下班被誤算滿 8 小時工時；14:00 到班的人正常工時會一路浮動到 23:00，兩者都不符合預期 |
| （到班延遲量） | 浮動午休的偏移量直接用 `punch_in_time − expected_start`，沒有上限 | 新增 `compute_arrival_delay()` 統一延遲量來源，上限為 `grace_period_minutes`；到班時間已達表定午休開始時，錨點改為 `max(expected_start, 表定午休結束)` | 12:02 到班（無請假）應算到表定下班時間整（18:00），13:20 到班應封頂在 18:10——單靠原本的偏移量算法算不出這兩個邊界情境 |
| （秒數雜訊） | 工時計算直接用帶秒的打卡時間相減 | 入口一律截斷到分鐘 | 09:02:40 上班、12:02:10 下班算出 2.99 小時而非直覺的 3.00 小時 |
| （午休設定） | `lunch_start_time`／`lunch_end_time` 建立後只能直接改資料庫，無法透過 API 修改 | `PUT /settings` 開放修改，並驗證「上班 < 午休開始 < 午休結束 < 下班」 | 工時規則全部繞著午休區間運算，若午休本身不可設定，「規則跟著考勤設定變動」這條原則就有破口 |

### 批 B：出勤資料模型改為純衍生（對應「資料庫設計」相關回報）

| # | v1.4 原內容 | v1.5 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （核心） | 補打卡／請假核准時直接 UPSERT 覆蓋 `attendances`，另用 `original_punch_in_time`／`original_punch_out_time` 保留覆蓋前的值 | `attendances` 只保存原始打卡事實；核准只更新申請單狀態；生效值（`effective_*`）由新增的 `attendance_effective.py` 於讀取時 join 已核准申請單即時算出；移除 `original_punch_*` 兩欄（migration `008_attendance_raw_only.sql`） | 覆蓋模型的四項持續成本：多一條寫入路徑就多一個「忘記同步覆蓋」的失敗模式、考勤設定調整後歷史資料無法回溯、撤銷核准做不到「反向覆蓋」、`status`／`work_hours` 從未真正保存原始版本；詳見 §4.2 |
| （曠職排程） | 判斷是否標記曠職時，額外檢查已核准請假／待審申請是否涵蓋整天 | 職責單純化為「該工作日完全沒有出勤列就補 absent」，是否請假交給讀取端判斷 | 曠職排程只負責原始事實，生效狀態的判斷不該分散在兩個地方各做一次 |
| （分頁） | `GET /attendance/me` 在 SQL 層 `LIMIT`／`OFFSET` 分頁 | 分頁改在應用層（先撈當月全部原始列、解析生效值、再切頁） | 生效值需要合併已核准申請單才能算出，SQL 層無法直接分頁 |
| （匯出原始資料） | `filters.raw` 布林值切換同一個 `attendance` 匯出類型的欄位來源 | 移除 `raw` 參數；拆成獨立的 `attendance-raw` 匯出類型（批 E） | `original_punch_*` 欄位已移除，`raw` 參數這個切換點失去依附的資料來源，必須跟著重新設計 |

### 批 C：讀取端 API 與前端 UI 接上生效值（對應「出勤狀態顯示」相關回報）

| # | v1.4 原內容 | v1.5 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （狀態顯示） | `status === 'normal'` 時仍與早退徽章並列顯示，讓使用者無法判斷這天到底算不算異常 | `AttendanceStatusBadges` 共用元件：`normal` 且同時早退／未打下班卡時，不顯示「正常」徽章 | 使用者實測回報：出勤狀態中，正常跟早退兩個狀態會同時顯示，造成混淆 |
| （狀態篩選） | 出勤查詢（個人／全公司）不支援依狀態篩選 | 新增 `status` 查詢參數，比對生效值，並新增 `early_leave`／`missing_punch_out` 兩個衍生篩選值 | 常見需求：只看曠職或遲到的日子 |
| （未打下班卡） | 忘記打下班卡的日子顯示為「正常」但工時空白，沒有任何提示 | 讀取時衍生 `is_missing_punch_out` 判定，前端顯示「未打下班卡」徽章 | 這種狀態應該被視為異常、需要處理，而非讓使用者誤以為出勤正常 |
| （首頁總覽） | 「本月出勤總覽」分「曠職」「遲到」兩個獨立區塊 | 合併為單一「本月有 N 天異常狀態未處理」，涵蓋曠職／遲到／早退／未打下班卡 | 使用者要求：不要分曠職或遲到，直接列出本月異常天數 |
| （申請中格式） | 補打卡項目顯示原始 `target_date`（含年份、`-` 分隔），請假／加班項目顯示不含年份的格式（`/` 分隔），同一份清單三種格式並存 | 統一為「日期時間在前、申請類型在後」，抽出共用的 `frontend/src/utils/datetime.js` | 使用者要求：申請中列表格式混亂，應統一 |

### 批 D：加班申請解除整點/半點鎖定、新增起算點防呆（對應「加班申請」相關回報）

| # | v1.4 原內容 | v1.5 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （時數計算） | 加班起訖時間須對齊整點或半點，否則回 400 | 移除對齊限制；時數改為以 30 分鐘為單位無條件捨去 | 實測：18:40 加班到 21:10（150 分鐘）應為完整 2.5 小時，卻被整點／半點限制直接擋下 |
| （起算點防呆） | 加班申請完全不驗證與當天出勤的關係 | 新增兩道防呆：當天有待審核申請時須先完成審核；起始時間不得早於當天生效出勤算出的加班認列起算點 | 使用者要求：加班要先確認當天正常工時沒問題才能申請 |

### 批 E：匯出報表拆成三個獨立出勤類型（對應「匯出報表」相關回報）

| # | v1.4 原內容 | v1.5 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （匯出類型） | 單一 `attendance` 類型 + `raw` 勾選框切換顯示原始或修正後資料 | 拆成三個獨立類型：`attendance`（生效出勤）、`attendance-raw`（原始打卡事實）、`attendance-changes`（申請異動紀錄，含審核者／審核時間／申請內容） | `original_punch_*` 欄位隨純衍生模型移除，`raw` 參數失去依附的資料來源；三種資料語意不同，拆開比一個參數切換更清楚 |
| （部門篩選文案） | 出勤匯出的員工下拉標示「員工（留空＝所屬部門全部／全公司）」 | 改為單純「員工」 | 使用者要求：下拉選單本身已有空值選項，不需要額外提示留空的意義 |
| （下載錯誤訊息） | `responseType: 'blob'` 讓下載失敗時的 JSON 錯誤內容讀不到，永遠顯示固定的 fallback 文字 | 下載路徑改為非同步讀取 Blob 文字後再解析 JSON | 403／400 的實際錯誤原因（如「尚未指派所屬部門」）在下載路徑上完全顯示不出來 |

### 批 F：展示種子資料時序與劇本修正（對應「資料庫預設檢查」相關回報）

| # | v1.4 原內容 | v1.5 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （時序矛盾） | 三張申請單表的 INSERT 皆未指定 `created_at`，落到 `DEFAULT now()` 的真實牆鐘時間，與寫死的 `reviewed_at` 時序矛盾（如「送出 8/25、審核 8/12」） | 所有申請單一律明確指定 `created_at`，保證早於 `reviewed_at`；歷史回填（`backfill_history.py`）的已核准請假同步修正，不再讓 `created_at` 等於 `reviewed_at`（零前置時間） | 使用者實測回報：送出時間比審核時間還晚不符合常理 |
| （8/10 劇本） | 病假申請被駁回，但 `reviewer_id`／`review_note`／`reviewed_at` 皆為空；當天出勤資料由隨機回填決定，與請假劇本無關 | 補上審核者與駁回備註；當天出勤明確設為「較晚到班（10:40）、判定遲到」，與駁回的病假共存但互不影響 | 已駁回的申請單同樣不可能沒有審核者；出勤與請假申請的關聯性應該一致、可驗證 |
| （8/17 劇本） | 待審核補上班卡當日，出勤紀錄的上班卡被清空、只留下班卡，違反「沒有上班卡就無法打下班卡」的系統規則 | 改為「忘記打上班卡、中午才臨時補打（14:20，判定遲到）、下班後送出補打卡申請要求更正為實際到公司時間（09:03）」 | 使用者描述的真實動線：先隨便打卡、下班後系統跳出遲到、再送補打卡申請 |
| （加班樣本） | `overtime_requests` 僅有 1 筆待審核樣本 | 補上已核准與已駁回樣本，三種狀態皆有 | 審核相關畫面需要三種狀態的樣本才能完整展示 |

## 附錄 F：v1.6 修訂對照表

使用者實機測試 v1.5 後回報 15 項問題，依範圍分 8 批（A–H）完成。核心是把「遲到寬限」從單向延遲改為對稱的雙向緩衝，並補上種子資料的結構性自洽驗證，取代 v1.4／v1.5 兩度發生的手改數字模式。

### 批 A：緩衝時間雙向化、秒數一致性修正（對應「工時計算」「打卡狀態顯示」相關回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （偏移量方向） | `compute_arrival_delay()` 只處理遲到，提早到班一律 clamp 為 0，午休不會提前 | 改名 `compute_arrival_offset()`，值域改為 `[-grace, +grace]`；新增 `compute_work_start()` 作為工時起算點 | 實測：08:48 上班／12:48 下班，午休沒跟著提前，把提早到班多做的時間誤算進工時（3.20 小時而非 3.00） |
| （遲到判定粒度） | `judge_status()` 無 `expected_start` 的分支以「秒」為粒度比較 | 兩條路徑一律截斷到「分鐘」再比較 | 實測：09:10:40 判遲到、09:10:00 判正常，同一個「9 點 10 分」因秒數不同判成不同結果 |
| （假日加班起算點） | `compute_overtime_eligible_start()` 非工作日分支直接回傳未截斷的 `punch_in_time` | 同樣先截斷至分鐘 | 假日 08:56:37 打卡後申請 08:56 開始的加班，被自己的防呆擋下並顯示「加班最早可從 08:56 開始申請」這種自相矛盾的訊息 |

### 批 B：請假時數套用緩衝窗（對應「請假時數計算」相關回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （工作時間窗） | `calculate_leave_hours_by_day()` 的交集窗口卡死在表定 `work_start_time`／`work_end_time` | 窗口改為 `[work_start − grace, lunch_start]` 與 `[lunch_end, work_end + grace]`，但只在整個請假區間真正的頭尾兩端套用緩衝，多天請假中間維持表定時間 | 實測：11:56 上班、17:56 下班的人請假 08:56–11:56 應為完整 3.00 小時，卡死表定時間會少算 4 分鐘（算出 2.93）；若不限頭尾兩端，會讓「週五 09:00 到週一 18:00」這類剛好卡整點的多天請假被誤多算 20 分鐘 |

### 批 C：加班扣午休、新增種子資料業務規則驗證（對應「加班時數」「資料庫預設檢查」相關回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （加班扣午休） | `calculate_overtime_hours()` 純區間長度，不扣午休 | 先扣除與表定午休重疊的部分再捨去到 30 分鐘 | 假日出勤橫跨午休的加班申請（如 08:56–20:56）會把休息時間也算成加班 |
| （種子加班時間） | 三筆種子加班申請的起始時間寫死 18:30／18:00／18:00 | 改由 `compute_overtime_eligible_start()` 依當天出勤實際推算 | 當天出勤（09:05 上班／18:10 下班）算出的最早可申請時間是 18:35，寫死的時刻早於此，種子資料自己過不了 v1.5 剛加上的加班起算點防呆 |
| （驗證方式） | 種子資料的正確性僅靠零星抽查特定劇本 | 新增 `test_seed_business_rules.py`，全表掃描每一筆 `attendances`／`leave_requests`／`overtime_requests` 是否通過目前業務規則重算 | v1.4、v1.5 都曾發生「種子資料寫死的示範數字違反系統自己剛加上的規則」，事後才由使用者實測發現；補測試把「種子資料必須自洽」變成結構性防線，不再是抽查式的人工紀律 |

### 批 D：展示時鐘即時顯示（對應「時鐘顯示與打卡時間不一致」回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （時鐘顯示） | 前端展示時鐘只在頁面掛載時 `GET /demo/clock` 一次，之後畫面凍結不再更新 | 新增 `useVirtualClock` hook：本地每秒依上次校正的偏移量推算，每 60 秒重新呼叫 API 校正 | 後端虛擬時鐘＝虛擬錨點＋真實流逝時間，會持續走動；實測：登入時顯示 09:08，停留數分鐘後打卡卻記錄成 09:12 |

### 批 E：晚下班提示改寫、新增出勤備註欄位（對應「晚下班提示門檻」「原始資料保留」相關回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （提示門檻） | 前端寫死「下班打卡時間 ≥ 19:00」才跳出提示 | 改為後端算出的「正常工時結束時間 + 1 小時」（`late_punch_out_threshold`） | 實測：08:50 上班、18:50 下班已加班 30 分鐘卻不會跳出提示，19:05 下班卻一律跳出，兩者不一致 |
| （私人事務原因） | 選擇「算作處理私人事務」時原因文字不落地儲存（見附錄 D「已知範圍限制」） | 新增 `attendances.note` 欄位與 `POST /attendance/today/note`，由伺服器寫入固定文字 | 人資列印出勤紀錄時，需要看到員工當天留那麼晚的原因 |

### 批 F：出勤顯示與篩選修正（對應「出勤異動顯示」「狀態篩選」「UI 配色」相關回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （異動標記） | 只有已核准補打卡會在上班時間旁顯示「已異動」，被駁回的請假或待審核的補打卡完全看不出這天有異動過 | 新增 `has_changes`（不論狀態），於日期旁標記；與 `is_adjusted`（生效值真的被改動）語意分開 | 8/10 病假被駁回、8/17 補打卡待審核，這兩天目前完全看不出來有異動過 |
| （狀態篩選） | `status=normal` 只比對 `effective_status`，未打下班卡／早退的日子仍會被篩入 | 篩「正常」時同時要求 `not effective_is_early_leave and not is_missing_punch_out` | 這兩者的 `effective_status` 仍是 `normal`，但畫面會顯示對應異常徽章，篩選結果卻宣稱正常 |
| （圖示配色） | date/time 輸入框深色底，但原生日曆／時鐘圖示為瀏覽器預設的黑色，幾乎看不見 | 全域 CSS 對 `::-webkit-calendar-picker-indicator` 套用 `filter: invert(1)`；移除 `DemoClockControl` 原本另外套用的 `color-scheme:dark`，避免與新規則疊加互相抵銷 | 圖示疊在深色底板上難以辨識 |

### 批 G：部門與員工下拉連動（對應「全公司出勤篩選」「匯出報表篩選」相關回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （下拉連動） | 全公司出勤與匯出報表頁選了部門後，員工下拉仍列出全公司所有人 | 員工下拉改為隨已選部門連動過濾，全公司出勤頁篩選順序調整為部門在使用者之前 | 選了部門卻要在全公司清單裡找人，不符合篩選的直覺用法；`manager` 既有的部門限制不受此連動邏輯影響 |

### 批 H：使用手冊與文件同步（對應「首頁專案說明」回報）

| # | v1.5 原內容 | v1.6 修訂 | 理由 |
| :--- | :--- | :--- | :--- |
| （登入頁說明） | 登入頁「查看專案說明」直接渲染完整的 `README.md`（含技術決策、取捨紀錄等開發向內容） | 新增面向使用者的 `docs/USER_GUIDE.md`，登入頁改渲染這份手冊；`README.md` 回歸純開發文件 | 開發文件的技術決策與取捨紀錄對一般使用者是雜訊，使用手冊該講的是「這是什麼、怎麼用」 |
