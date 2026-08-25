# Employee Portal

企業員工管理與出勤系統 —— 涵蓋打卡、請假／加班／補打卡申請與審核、場地借用、員工與部門管理、
一鍵重置展示資料，並附完整的雲端部署設定與 CI。

畫面截圖置於 `docs/screenshots/`（建置作品集時請自行補上實際截圖）。

## 功能總覽

| 模組 | 說明 |
| --- | --- |
| 認證與 RBAC | JWT 登入、新建帳號首次登入強制改密碼、`admin` / `manager` / `employee` 三種角色、**唯一管理者**（系統同時只能有一位 admin） |
| 出勤紀錄 | 上下班打卡、彈性工時遲到／正常工時上限判定、午休自動扣除、假日出勤識別、**曠職自動標記**排程 |
| 申請單 | 補打卡（同日禁止重複申請）、請假、加班（以半小時為單位）三種申請單，共用審核狀態機，manager 禁止自審、**admin 因無代理人豁免自審限制** |
| 假別配額 | 特別休假依到職週年制（勞基法第 38 條）、事假／病假／公假依曆年制，即時換算為小時的剩餘量視覺化 |
| 國定假日 | `admin` 可維護年度國定假日，影響工作日判定、請假時數計算與曠職標記 |
| 場地借用 | 場地時段預約與時間軸視覺化，應用層預檢＋資料庫排除約束雙層防護不重複預約 |
| 員工資訊 | 全公司通訊錄（含分機、到職日），任何角色皆可查詢；建立／編輯／刪除仍限 `admin` |
| 展示資料重置 | `admin` 一鍵清空並重載展示種子資料，正式環境另有閒置自動重置 |
| 部署與 CI | Render／Vercel／Neon 部署設定，GitHub Actions 三層測試 |

## 架構說明

### Monorepo 結構

```
employee-portal/
├── backend/          FastAPI API（routers → services → repositories，v1.3 由 Node/Express 轉譯）
├── frontend/         React + Vite SPA
├── db/               migration、seed（跑腳本改為 backend/app/db_scripts/*.py）
├── e2e/               Playwright 端對端測試
├── .github/workflows/ GitHub Actions CI
├── render.yaml        後端（Render）部署設定
├── vercel.json         前端（Vercel）部署設定
└── docker-compose.yml  本機開發與測試用 PostgreSQL
```

前端仍以 npm workspace 管理；後端自 v1.3 起改為獨立的 Python 專案（`backend/requirements.txt`），
根目錄 `package.json` 的 `dev` / `test` / `db:*` 指令改為呼叫對應的 Python 模組。

### 技術棧

- **後端**：Python 3.12、FastAPI、`asyncpg`（原生 SQL，無 ORM）、Pydantic（驗證）、`PyJWT`、
  `bcrypt`、`structlog`（結構化日誌）、`aiosmtplib`（容錯發信）、`APScheduler`（曠職自動標記／
  展示資料閒置重置排程）。v1.2 前為 Node.js + Express 5，v1.3 轉譯為 FastAPI，API contract（路徑、
  方法、request/response 格式、狀態碼）維持不變，前端與 Playwright e2e 皆不需改動斷言。
- **前端**：React 19、Vite、React Router 7、Tailwind CSS、axios。
- **資料庫**：PostgreSQL 16，`btree_gist` 延伸模組供場地預約的排除約束使用。
- **測試**：pytest（後端單元與整合測試，`httpx.AsyncClient` 打 API）、Vitest（前端）、
  Playwright（端對端測試）。

### 部署拓撲

```
使用者瀏覽器
    │
    ▼
Vercel（frontend，靜態 SPA）
    │  fetch /api/*
    ▼
Render（backend，FastAPI API，免費方案會冷啟動）
    │
    ▼
Neon.tech（PostgreSQL，Serverless）
```

前後端為不同網域（`*.vercel.app` / `*.onrender.com`），因此認證採 Bearer Token 而非 Cookie
（理由見下方「技術決策」）。

## 本機啟動步驟

```bash
# 1. 啟動本機 PostgreSQL（開發用 5432、測試用 5433 兩個容器）
docker compose up -d

# 2. 複製環境變數範例並視需要調整
cp .env.example .env

# 3. 安裝相依套件（前端經 npm workspace；後端為獨立 Python 環境）
npm install
pip install -r backend/requirements.txt

# 4. 執行資料庫遷移與種子資料
npm run db:migrate
npm run db:seed

# 5. 啟動前後端開發伺服器（並行）
npm run dev
```

啟動後開啟 `http://localhost:5173`，以任一展示帳號（見下方「展示帳號」）登入即可。

## 技術決策與取捨

### Bearer Token 而非 HTTP-only Cookie

前端部署於 `*.vercel.app`、後端部署於 `*.onrender.com`，兩者是不同 site。Cookie 方案必須是
第三方 Cookie，需要 `SameSite=None; Secure` 加上 `withCredentials` 與 CORS `credentials: true`。
在 Safari ITP、Brave 與 Chrome 逐步收緊第三方 Cookie 的環境下，這代表**面試官用 Safari 打開
作品集可能直接登不進去**——對一個以「無阻礙體驗」為目標的展示專案，這是不可接受的失敗模式。
`SameSite=None` 也等於放棄 SameSite 的 CSRF 防護，還得再補一層 CSRF token。

因此改採登入回傳 token 字串、前端存 `localStorage`、axios 攔截器統一附加 `Authorization` 標頭。
**已知代價**：`localStorage` 可被 JS 讀取，站台若有 XSS 則 token 可能外洩；緩解方式是不使用
`dangerouslySetInnerHTML`、依賴 React 預設的輸出轉義。這是有意識的取捨，不是疏忽。

### 密碼雜湊：Python `bcrypt`

v1.2（Node 版）用 `bcryptjs` 而非 `bcrypt`，理由是 `bcrypt` 的原生模組需要 `node-gyp` 編譯，容易
在缺少工具鏈的環境安裝失敗。v1.3 轉譯為 Python 後改用官方 `bcrypt` 套件——它同樣是原生擴充，但
針對常見平台（Linux/macOS/Windows、x86_64/arm64）皆提供預編譯 wheel，`pip install` 不需要本機
編譯工具鏈，因此沒有 Node 版 `bcrypt` 在 Windows／部分雲端建置容器上會遇到的安裝失敗問題，
salt rounds 沿用相同的 10。

### 場地預約採用資料庫排除約束

場地借用採**雙層防護**：應用層先以 SELECT 預檢，命中衝突則回 409 並附上衝突時段與預約人姓名的
友善訊息；同時 INSERT 仍會觸發資料庫的 `EXCLUDE` 排除約束（`no_double_booking`）作為最終正確性
保證。

**為何兩層都要（TOCTOU）**：若只有應用層的 SELECT 預檢，兩個並行請求可能同時通過檢查（因為此時
都還沒 INSERT），然後兩者都成功寫入——這是典型的 Time-Of-Check to Time-Of-Use 競態。Node 的事件
迴圈在等待資料庫 I/O 時會處理其他請求，Render 上也可能有多個 instance，這不是理論問題。反過來若
只依賴資料庫約束，使用者只會收到 PostgreSQL 內部格式的錯誤，不知道跟誰撞、撞在哪。兩層各司其職：
一層給人看（友善訊息），一層給機器保證（正確性），`errorHandler` 將排除約束觸發的 `23P01` 轉譯為
409。

排除約束使用半開區間 `tstzrange(start_time, end_time, '[)')`，與應用層判定式
`start_time < :new_end AND end_time > :new_start` 在數學上等價，使首尾相接的時段不算衝突。

### 時區處理策略

原則是「存 UTC、算用台北、顯示用台北」（見 `backend/app/utils/datetime_utils.py`）：資料庫一律以
`TIMESTAMPTZ`（UTC）儲存；任何「今天是哪一天」「是否遲到」等業務判斷，一律先透過集中的時區工具
（`get_business_date()` / `to_taipei()`，內部使用 `zoneinfo.ZoneInfo` 搭配 `APP_TIMEZONE`，預設
`Asia/Taipei`）換算至台北時區再判斷，不使用伺服器本地時間或硬編碼時區字串。前端顯示時同樣統一
轉換為台北時區格式化。

### 唯一管理者，不設代理人

系統設計上**同時只允許存在一位 `admin`**：建立使用者或把任何角色改成 `admin`，若系統已有一位
admin，一律回 400（`SINGLE_ADMIN_ONLY`）；同時保留「最後一位管理者不能被降級」的既有保護，避免
零管理者的死局。這是刻意的營運設計，不是遺漏的功能——本專案的定位是單一管理者自行維運，不走多
管理者互相制衡、輪替代理的科層設計。

**連帶影響 §3.1 的禁止自審規則**：由於 admin 沒有代理人可以審核自己送出的申請單，admin 審核自己
的申請時**豁免**禁止自審限制（`manager` 仍維持原規則不能自審——manager 之上還有 admin 可以處理，
不像 admin 沒有備援）。待審清單的查詢也對應調整：admin 的待審清單包含自己送出的申請，否則這條
豁免規則會是死 code（永遠看不到自己的申請出現在清單裡）。

### 彈性工時的工時與加班計算

`work_hours` 只反映「正常工時」，超過的部分一律不自動計入，需要另外送加班申請經審核才算數
（見 `backend/app/services/attendance.py` 的 `calculate_work_hours()`）。核心規則：

1. **`expected_start`（當日應到班時間，v1.4 新增）取代「表定上班時間」作為遲到判定與浮動午休的
   基準**：無請假時 `expected_start` 恆等於表定 `work_start_time`，行為與 v1.3 完全相同；若當日
   有已核准請假從表定上班時間起連續涵蓋（例如上午請假 09:00–12:00），`compute_expected_start()`
   會把基準往後推到請假結束時間，若剛好落在表定午休區間內再推到午休結束——半天假下午回來上班
   本就有一段午休銜接，不該被算成遲到。**這修正了一個真實回報的 bug**：v1.3 遲到判定與浮動午休
   一律以表定 09:00 為基準，上午請假 3 小時、下午 13:06 到班的情境下會被誤判遲到、工時也因為
   浮動午休算重複而多扣一次；v1.4 起 `expected_start` 會正確落在請假結束後的 13:00，13:06 到班
   判定為 `normal`，工時正確算出 5 小時（而非誤算的 4 小時）。
2. **午休跟著 `expected_start` 浮動**（v1.3 批次三 #16 引入浮動概念，v1.4 把基準從「表定上班時間」
   換成 `expected_start`）：午休區間＝表定午休（預設 12:00–13:00，見
   `system_settings.lunch_start_time`／`lunch_end_time`）平移「`punch_in_time` − `expected_start`」
   這個偏移量；偏移為負（早到）時 clamp 為 0，不把午休往前推。無請假時例：09:10 上班（偏移 10
   分鐘）→ 午休浮動為 12:10–13:10，與 v1.3 行為相同。**這修正了 v1.2 的一個邊界錯誤**：舊版午休
   固定在 12:00–13:00，若有人極晚到班（例如 14:00 才上班，已過原本午休時段），舊邏輯會判定「已經
   錯過午休」而完全不扣，等於讓極晚到的人白賺 1 小時工時；新版無論何時上班，自己的午休永遠會在
   「上班後固定時距」發生並確實扣除。
3. **正常工時結束時間同樣是浮動的，跟著實際上班時間與上述浮動午休一起走**：從實際
   `punch_in_time` 開始累積「表定工時 − 午休時長 − 當日已核准請假時數」（v1.4 起午休時長改用
   `lunch_start_time`／`lunch_end_time` 實際配置值計算，不再硬編碼固定 1 小時——管理者若調整午休
   長度，工時計算須同步跟著變動；預設 09:00–18:00、1 小時午休、無請假 → 8 小時，跟著
   `system_settings` 連動，不寫死 8），扣掉浮動午休後累積滿的那個時間點就是當天的正常工時結束
   時間。例：09:10 上班（無請假）→ 正常工時結束於 18:10（09:10–12:10 的 3h ＋ 13:10–18:10 的
   5h）。若浮動後的午休窗已整段落在 `punch_in_time` 之前（例如上午請假、下午銜接午休後才來上
   班），代表午休已經在請假期間內經過，不再重複扣除，正常工時直接從 `punch_in_time` 累加到底。
4. **加班前須有 30 分鐘休息**：加班要被認列，時數須從「正常工時結束時間 + 30 分鐘」才起算——沿
   用上例即為 18:40。這是政府規定正常班與加班之間須有合理休息的精神，而非固定寫死某個時鐘時間。
5. **早退（`is_early_leave`，v1.4 新增）**：下班打卡時間早於「正常工時結束時間 − 遲到寬限分鐘」
   即標記，緩衝沿用同一組 `grace_period_minutes`，不新增獨立設定欄位；判定式見
   `judge_early_leave()`。詳見下方「早退用獨立布林欄位」技術決策。
6. **非工作日（週末／國定假日）沒有「正常工時」的概念**：打卡狀態記為 `holiday_work`，整段扣除
   午休後的在班時間都待認列為加班，沒有 30 分鐘緩衝（因為沒有正常班可言）。
7. **下班打卡超過 19:00** 是另一個獨立、固定的機制：v1.4 起改為先完成下班打卡（出勤紀錄反映真實
   下班時間），再詢問這段時間是處理私人事務還是要申請加班，跟上述「加班可認列時數的起算點」是
   兩件事，不隨個人彈性工時浮動；**舊版依賴瀏覽器真實時間判斷是否超過 19:00**，展示虛擬時鐘撥到
   21:00 時瀏覽器真實時間通常還沒到，彈窗永遠不會跳出來，v1.4 改為完全依後端回傳的
   `punch_out_time`（虛擬時鐘）判斷。

#### 兩套午休邏輯：出勤浮動 vs. 請假固定（刻意的差異，非不一致的 bug）

上面的「浮動午休」只用在**出勤 `work_hours` 計算**（`attendance.py` 的
`_floating_lunch_window()`）。**§4.3 請假時數計算（`leave_hours.py`）維持固定午休**：
逐日交集時一律扣掉表定的 `lunch_start_time`／`lunch_end_time`，不套用任何偏移量。

**理由**：浮動午休的偏移量是從「實際 `punch_in_time`」算出來的，但請假期間根本沒有打卡
時間可供計算偏移——無法回答「如果這天有來上班，會是幾點上班」這個問題。與其為了統一而
發明一個不存在的假設打卡時間，不如讓請假時數維持最直觀的「依表定時間固定扣除午休」。
兩處計算依據不同的資料（一個有實際打卡時間、一個沒有），得出的規則本就不該相同，日後
若看到出勤與請假的午休扣除方式不一樣，這是設計如此，不是需要修的 bug。

### 出勤異動顯示：join 查詢，不新增稽核表

`GET /api/attendance/changes` 把 `punch_requests`／`leave_requests` 兩張申請單表
`UNION ALL` 成統一時間軸（`source`、`status`、`submitted_at`、`reviewer_name`、`reviewed_at`、
`review_note`），依 `(user_id, 日期)` 分組回傳，而不是另建一張 `attendance_audit_log` 表。

**理由**：目前系統沒有、也不會有「繞過申請單直接覆蓋出勤」的路徑——每一筆 `attendances` 的
異動都能從對應的申請表以 `(user_id, punch_date)` 完整回推。稽核表在這個前提下只是衍生資料的
重複儲存，多一張表就多一條「寫入路徑漏寫 audit log」的失敗模式，而它能提供的資訊 join 查詢
已全部涵蓋。**若未來新增 admin 直接覆蓋出勤的功能，這個決策必須重新評估**：直接覆蓋沒有對應
申請單可回推「異動前後的值」，屆時必須改採獨立的稽核表方案。

### 可調展示虛擬時鐘：全面覆蓋「現在」

公開展示環境無法要求每一位訪客「假裝現在是某一天」，因此新增一張恆為單列的 `demo_clock` 表
（`real_anchor`／`virtual_anchor`），`get_virtual_now() = clamp(真實現在 + offset, 2026-08-24
00:00 ~ 08-31 23:59:59.999999)`，並全面取代打卡時間戳、申請單 `created_at`、審核 `reviewed_at`、
曠職自動標記的「今天」、`employee_no` 的年份等所有業務時間來源（`backend/app/utils/clock.py`）
——後端程式碼規則是：任何需要「現在時間」的地方一律呼叫 `get_virtual_now()`，不得再呼叫
`datetime.now()` 或依賴 PostgreSQL 的 `DEFAULT now()`。同一次 HTTP 請求內多次呼叫會回傳同一個
快取值（避免同一次打卡的 `punch_date` 與 `punch_in_time` 因兩次呼叫跨過秒界而不一致），由
`main.py` 的中介層在每個請求開始時重設。任何登入角色皆可透過 `GET`／`PUT /api/demo/clock`
調整虛擬時間，前端時鐘控制元件固定在 `AppShell` 頂端。

**與展示資料自動重置的分工是刻意分開的**：`demo_auto_reset.py` 判斷「連續閒置多久該觸發重置」
仍然使用**真實時間**（`time.monotonic()`）而非虛擬時間——虛擬時鐘一旦被訪客調到展示視窗上限
就會停在原地不再前進，若閒置判斷也依賴虛擬時間，一旦虛擬時鐘停住，閒置計時就永遠不會超過
門檻，重置機制會直接失效。虛擬時鐘本身回到預設值（2026-08-24 09:00）則是每次展示資料重置時，
種子 SQL 的 `demo_clock` UPSERT 順帶完成，不需要額外機制。

### 歷史出勤回填：固定亂數種子

`backend/app/db_scripts/backfill_history.py` 併入 `demo_seed.py` 的流程，回填
2026-05-01~08-23 期間全公司（**v1.4 起含 admin**，v1.3 曾排除管理者角色，導致 admin 帳號完全
沒有歷史出勤紀錄可供展示，屬於遺漏）的歷史出勤，比例固定為 `normal` 85%／`late` 8%／
`absent` 2%／已核准請假 5%。隨機分配使用固定種子 `random.Random(42)`（而非模組層級共用的
`random`），確保每次展示資料重置都產出完全相同的歷史紀錄——如果不固定種子，這次重置某員工
在某天遲到、下次重置又變成別的日子，對外展示的一致性會很差。工時／請假時數不手刻 literal，
一律呼叫既有的 `calculate_work_hours()`／`calculate_leave_hours_by_day()`，確保回填資料永遠
跟正式的工時計算規則同步。實作上算完全部資料才用 `unnest()` 批次寫入而非逐列 `INSERT`——這支
函式在每次展示重置、以及測試套件的每一個 fixture 重置時都會整套重跑，數百列逐列來回資料庫在
測試規模下會明顯拖慢執行時間。

### 匯出模組：僅 `.xlsx`，不做 PDF

`POST /api/exports/{kind}`（`kind` ∈ `employees`／`attendance`／`room-bookings`）支援欄位勾選
與篩選，預設回 JSON 預覽，`?format=xlsx` 回檔案下載。**刻意只做 `.xlsx` 不做 PDF**：PDF 產生器
（ReportLab／WeasyPrint／fpdf2）都不內建 CJK 字型，正式環境的 Python 容器也沒有預裝中文字型，
貿然實作會讓整份報表變成豆腐方塊；要修得把一個 10MB+ 的 TTF 塞進 repo 並在部署容器註冊，為了
一個展示用的匯出功能不划算。`openpyxl` 對中文零字型相依，且「使用者自選欄位」在試算表裡是
原生語意（欄就是欄），轉成 PDF 反而要自己處理欄寬與換頁。

`manager` 角色匯出時，`department_id` 篩選在 service 層強制覆蓋為自己所屬部門
（`_scope_filters()`），不信任前端傳來的 filter 值；`employee` 角色由路由層 `require_roles()`
直接擋在外面。

### 員工編號：資料庫序列，不接受前端傳入

`employee_no` 格式為 `EMP<年份><序號 3 碼>`（如 `EMP2026001`），在 `create_user()` 內與
`INSERT` 同一個交易用 `nextval('employee_no_seq')` 產生，不拆成「先查詢下一號、再組字串」兩步
——避免併發新增使用者時序號被搶走或重複。年份採展示虛擬時鐘的當下年份（`get_virtual_now()`），
與「全面覆蓋現在時間」的原則一致。Pydantic／驗證層完全不接受 `employee_no` 這個輸入欄位，
即使前端惡意夾帶也會被忽略。展示種子資料的 8 個帳號則直接在 `001_seed.sql` 寫死固定編號
（`EMP2026001`~`EMP2026008`），不吃 `employee_no_seq`——原因與歷史回填的固定亂數種子相同：
每次展示重置都要重新 `INSERT` 這 8 個帳號，若改用序列動態取號，編號會隨重置次數一直往上累加，
展示效果不穩定。

### 早退用獨立布林欄位，不擴充 `status` 列舉值（v1.4）

`attendances.is_early_leave` 是獨立的 `BOOLEAN` 欄位，不是把 `status` 列舉值擴充成
`early_leave` 或 `late_early_leave` 這類組合值。

**理由**：`status` 目前是 `normal`／`late`／`absent`／`holiday_work`／`on_leave` 的單一值，
同一天完全可能「既遲到又早退」（例如 09:25 遲到進、16:00 提早下班）。若把早退塞進同一個
`status` 欄位，只能二選一顯示——不是遲到被早退蓋掉，就是早退被遲到蓋掉，資訊必然遺失一半。
獨立布林欄位讓兩種狀態可以同時成立並同時呈現，前端在 `status` 徽章旁多顯示一顆「早退」徽章
即可（見 `AttendanceTable.jsx`／`TodayStatusCard.jsx`），不需要窮舉所有組合值。

判定式（`judge_early_leave()`）：下班打卡時間早於「正常工時結束時間 − `grace_period_minutes`」
即標記為早退；緩衝分鐘數刻意沿用上下班共用的同一組寬限設定，不新增獨立欄位——沒有證據顯示
早退需要跟遲到不同的容許誤差，若日後有這個需求再拆分即可。

### 原始打卡資料保留：`original_punch_in_time`／`original_punch_out_time`（v1.4）

補打卡申請核准後，`upsert_attendance()` 的 `merge=True` 路徑會直接把該日 `punch_in_time`／
`punch_out_time` 覆蓋成申請單的值（見「補打卡核准後的覆蓋邏輯」）。這個覆蓋是刻意設計、也是
系統唯一支援的「修正出勤」手段，但覆蓋之後，**當天實際上有沒有打卡、打的是幾點**這個原始事實
就從資料庫裡永遠消失了——除非另外找地方留一份。

`attendances` 新增 `original_punch_in_time`／`original_punch_out_time` 兩個 `TIMESTAMPTZ` 欄位
解決這個問題：

* **實際打卡（`merge=False`，即 `punch_in()`／`punch_out()`）**：`original_*` 與當次寫入的
  `punch_in_time`／`punch_out_time` 同值寫入——這代表「真的有打卡」的原始時間。
* **補打卡核准覆蓋（`merge=True`）**：`original_*` 完全不受影響。`ON CONFLICT` 的 `SET` 清單裡
  刻意不包含這兩欄，既有值原封不動保留；若該日原本沒有出勤列（核准直接建立新列），`original_*`
  維持 `NULL`——因為那天根本沒有真正打過卡，沒有原始值可言，不該假造一個。

用途是匯出模組的「匯出原始出勤資料」選項（見「匯出模組」一節）：HR 或稽核人員有時需要知道
「修正前」的原始出勤事實，而不是系統目前顯示的（可能已被補卡覆蓋過的）版本。`status`／
`work_hours` 沒有對應的原始版本可還原——系統從未在覆蓋當下額外保存覆蓋前的狀態與工時，這兩欄
匯出時一律維持修正後的結果。

## 已知範圍限制

以下項目經評估後**刻意不實作**，原因如下：

- **假別配額自訂**：特別休假／事假／病假／公假的配額公式（勞基法第 38 條與曆年制）寫死在
  `backend/app/services/leave_quota.py` 的純函式中，不開放 `admin` 於後台調整數字。若企業有優於法定基準的
  配額政策，需要修改程式碼，這是刻意的簡化（配額規則本就該以法規為準，不該讓每個 admin 各自
  定義出不一致的基準）。
- **主管優先預約權限**：`SPEC.md` §3 的權限矩陣提到但未定義具體語意（是插隊？是保留時段？還是
  可覆蓋他人預約？）。在規格明確前不揣測實作——揣測錯誤的成本高於未實作。
- **跨日班別**：資料模型是單一 `punch_date` 對應一天的打卡紀錄，夜班跨越午夜需要不同的資料模型，
  超出目前範圍。
- **申請單撤回**：使用者可重新提出申請，避免引入「已審核後撤回」的狀態機複雜度；但同一天的補
  打卡若已有待審或已核准的申請，會被擋下重複申請（見下方技術決策）。
- **下班打卡逾時原因不落地儲存**：下班打卡超過 19:00 會彈窗詢問「處理私人事務」或「申請加班」，
  但選擇「處理私人事務」時不會把原因文字寫進資料庫（沒有對應欄位、也沒有下游報表需求），純粹是
  互動提示，不影響 `work_hours` 計算。
- **手動填寫登入表單仍會觸發瀏覽器的記住密碼提示**：這是瀏覽器對一般登入表單的正常行為（偵測
  到 `<form>` 送出＋密碼欄位有值），不是本專案要修正的對象。真正修掉的是「一鍵代入」按鈕造成的
  提示——原本按鈕會把展示帳密寫進 `type="password"` 的 input，讓 Chrome 誤判為「JS 完成的登入」
  而跳出提示；修法是一鍵代入不再寫入任何 input（見下方技術決策），純手動輸入登入的使用者仍會
  看到瀏覽器詢問是否儲存密碼，這是預期中、且對此類帳密不敏感之展示帳號無害的行為。

## 展示帳號

登入頁提供「一鍵代入」按鈕，點擊後自動代入帳號密碼並登入：

| 角色 | 電子郵件 | 密碼 |
| --- | --- | --- |
| 系統管理者 | `admin@demo.com` | `Admin123!` |
| 部門主管 | `manager@demo.com` | `Manager123!` |
| 一般員工 | `employee@demo.com` | `Employee123!` |

**這三組帳密固定不變**：`is_first_login` 種子值即為 `false`，一鍵代入登入後直接進入
儀表板，不會被導向改密碼頁；後端也在服務層鎖死這三組帳號的密碼變更請求（一律回
403），確保任何訪客都能隨時用上表的帳密登入，不會因為某人動過密碼而讓後面的人卡住。
想體驗「首次登入強制改密碼」功能，登入後由 `admin` 於「員工資訊」建立一個新的員工帳號，
新帳號預設 `is_first_login = true`，用該帳號登入即可看到完整流程。

若展示資料被玩亂，`admin` 登入後可於畫面右上角點擊「重置展示資料」，二次確認後一鍵清空並
重新載入以上種子資料，操作完成後會自動登出。正式環境（`NODE_ENV=production`）另外會
在**連續閒置超過 `DEMO_RESET_IDLE_MINUTES`（預設 15）分鐘**時自動觸發同一套重置，公開
展示只有一份共用資料庫，訪客建立的申請單、預約等業務資料會被清空重來——採「閒置才重置」
而非固定時間間隔，是為了不在某位訪客正在操作時把畫面資料清空，見
`backend/app/jobs/demo_auto_reset.py`。

## 測試

三層測試共用同一套 migration／seed／reset_database helper（`backend/tests/helpers/db.py`、
`backend/app/db_scripts/*.py`），本機與 CI 執行方式完全一致。

```bash
# 後端：pytest（單元＋整合測試，httpx.AsyncClient 直接打 ASGI app）
npm run test:backend

# 前端：Vitest ＋ @testing-library/react（元件測試）
npm run test:frontend

# 端對端：Playwright（需先 npm run build 或以 dev server 提供服務，webServer 設定見 e2e/playwright.config.js）
npm run test:e2e

# 一次跑後端＋前端
npm test
```

- **後端測試**涵蓋：認證與授權（含唯一管理者鎖定與 admin 自審豁免）、出勤打卡與彈性工時計算、
  曠職自動標記、假別配額計算、國定假日 CRUD、三種申請單與審核狀態機（含補打卡防重複、加班半小時
  單位）、場地預約的並行防護、員工資訊查詢、mailer 容錯、展示資料重置。
- **前端測試**涵蓋：受保護路由、角色守門（`RoleGate`）、打卡面板、審核對話框、場地借用頁、
  展示資料重置按鈕等關鍵互動元件。
- **E2E 測試**涵蓋登入流程、補打卡申請、場地借用與 `SPEC.md` §9.2 定義的驗收情境（見 `e2e/`）。

### 已修正：獨立重跑 pytest 曾經卡住或整批報錯（v1.5 批 0）

**歷史症狀**：`pytest` 以獨立 process 執行（例如只想重跑某幾個測試檔快速驗證修好的 bug）時，
輸出可能出現一長串 `E`（幾乎每個用到 `client` fixture 的測試都報錯），或整個 process
卡住不動——所有連線池連線都停在 idle／`ClientRead`，好幾分鐘都沒有新的查詢送出。

**根因**：`backend/tests/helpers/db.py` 的 `_ensure_migrated()` 用**process-local**的
`_migrated` 旗標判斷是否需要重跑 migration；每次啟動全新的 `pytest` process，這個旗標
都是 `False`，於是會把 `db/migrations/*.sql` 全部重新執行一次。但 `002_hr_expansion.sql`
會先把 `attendances_status_check` 收窄成 `('normal','late','absent','holiday_work')`，
之後 `004_leave_attendance_status.sql` 才放寬加入 `'on_leave'`——如果測試資料庫裡已經
有**前一次** pytest process 留下的 `status='on_leave'` 資料列，重新執行 002 會直接違反
既有資料，拋出 `CheckViolationError`，且發生在幾乎每個測試共用的 `client` fixture 裡。

**v1.4 當時的應對只是行程規範**（每次執行前手動下指令清空 schema），這個做法本身
就是問題——正確性繫於「有沒有人記得在每一次呼叫前執行一個額外步驟」，包括最容易
被跳過的「只是快速重跑一個檔案確認一下」情境。v1.5 批 0 已把它改成結構性修正：

**現行做法**：`_ensure_migrated()` 自己在套用 migration 之前執行
`DROP SCHEMA public CASCADE; CREATE SCHEMA public;`（`backend/tests/helpers/db.py`），
執行前重新呼叫一次既有的 `_assert_is_test_database()` 防線（確認資料庫名以 `_test`
結尾）——這是把整個 schema 砍掉的操作，防線要貼著危險動作寫，不能只靠模組載入時
那一次檢查。每個 pytest process 現在都保證從空 schema 開始，002/004 的收窄／放寬
順序衝突在測試路徑上不會再發生。**跑測試不再需要任何手動前置步驟**，直接
`python -m pytest -q` 即可，連續在兩個獨立 process 執行同一組測試也已驗證皆會通過。

底層的 migration 執行器**仍然不具冪等性追蹤**（沒有 `schema_migrations` 版本表，
每次都是全部重跑）——這件事本身沒變，只是測試路徑不再受它影響。`db/migrations/`
下的每一支 `.sql` 仍然必須自行保證可重複執行（`ADD COLUMN IF NOT EXISTS`、
`DROP CONSTRAINT IF EXISTS`、`ON CONFLICT DO NOTHING` 等既有慣例），對開發／正式庫
的 `python -m app.db_scripts.migrate` 仍然一體適用。

另外新增 `pytest-timeout`（`backend/pytest.ini` 的 `timeout = 120`）：任何測試若因為
其他未知原因卡住，會在 2 分鐘內以帶 traceback 的逾時失敗收場，不會再無限等待。

## 雲端部署

- **前端（Vercel）**：見 `vercel.json`，建置輸出目錄為 `frontend/dist`，並設定 SPA 路由改寫規則。
- **後端（Render）**：見 `render.yaml`，`healthCheckPath` 指向 `/api/health`。
- **資料庫（Neon.tech）**：連線字串自動偵測是否為本機以啟用 SSL，詳見
  `db/migrations/README.md`。
- 正式環境（`NODE_ENV=production`）若 `CORS_ORIGINS` 未設定或為萬用字元 `*`，應用程式啟動時
  會直接終止，避免以不安全的設定上線（見 `backend/app/config/settings.py`）。
