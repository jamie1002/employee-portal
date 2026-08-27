# Employee Portal

企業員工管理與出勤系統 —— 涵蓋打卡、請假／加班／補打卡申請與審核、場地借用、員工與部門管理、
一鍵重置展示資料，並附完整的雲端部署設定與 CI。

畫面截圖置於 `docs/screenshots/`（建置作品集時請自行補上實際截圖）。

本檔案是**開發向文件**（架構、技術決策、取捨紀錄），面向使用者的操作說明請見
`docs/USER_GUIDE.md`——登入頁「查看專案說明」按鈕渲染的就是那份手冊，不是這份 README
（v1.6 起改動：v1.5 以前直接把這份 README 渲染給使用者看，技術決策內容對一般使用者是雜訊）。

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

1. **`expected_start`（當日應到班時間）取代「表定上班時間」作為遲到判定的基準**：無請假時
   `expected_start` 恆等於表定 `work_start_time`；若當日有已核准請假從表定上班時間起連續涵蓋
   （例如上午請假 09:00–12:00），`compute_expected_start()` 會把基準往後推到請假結束時間，若剛好
   落在表定午休區間內再推到午休結束——半天假下午回來上班本就有一段午休銜接，不該被算成遲到。
   上午請假 3 小時、下午 13:06 到班的情境下，`expected_start` 會正確落在請假結束後的 13:00，
   13:06 到班判定為 `normal`。
2. **到班偏移量（`compute_arrival_offset()`，v1.5 訂定封頂、v1.6 改為雙向緩衝）同時是浮動午休、
   正常工時結束時間、工時起算點三者的唯一依據**：錨點預設為 `expected_start`；若打卡時間已達
   「表定」午休開始（注意是表定、不是浮動後的午休，避免循環依賴），錨點改為
   `max(expected_start, 表定午休結束)` 且下限收斂為 0——早上沒到的部分是損失掉，不會把整個上午
   的缺席都遞延成下午的延遲。偏移量值域固定為 `[-grace_period_minutes, +grace_period_minutes]`
   （跟遲到寬限同一組設定，不新增欄位）：**晚到為正值，午休與正常工時結束同步往後平移；早到為
   負值，同步往前平移**。例：12:02 到班（無請假，尚未過表定午休結束）→ 錨點推到 13:00、偏移量
   clamp 為 0；13:20 到班（已過表定午休）→ 錨點 13:00、偏移量 20 分鐘封頂為寬限分鐘數；08:48
   到班（提早 12 分鐘，超出緩衝）→ 偏移量封頂在 -10 分鐘。
   *（v1.6 修正：v1.5 提早到班一律 clamp 為 0，午休不會跟著提前，實測回報 08:48 上班、12:48
   下班會把提早到班多做的 12 分鐘誤算進工時，變成 3.20 小時而非 3.00。）*
3. **午休跟著到班偏移量浮動**：午休區間＝表定午休（預設 12:00–13:00，見
   `system_settings.lunch_start_time`／`lunch_end_time`）平移到班偏移量，可為負。無請假時例：
   09:10 上班（偏移 +10 分鐘，未超過預設寬限）→ 午休浮動為 12:10–13:10；08:55 上班（偏移 -5
   分鐘）→ 午休浮動為 11:55–12:55。
4. **工時起算點（`compute_work_start()`，v1.6 新增）＝ `max(實際打卡時間, expected_start + 偏移量)`**：
   偏移量非負時（準點或遲到）恆等於實際打卡時間，行為與 v1.5 完全相同；只有「提早到班超過緩衝」
   才會被墊高——提早超過緩衝的部分不計入工時，要認列請走加班申請。這是為了讓下方「正常工時結束
   時間」的累積式與封頂式在早到情境下也能給出一致、可解釋的答案。
5. **正常工時結束時間 = `min(封頂式, 累積式)`（v1.5 訂定、v1.6 改為雙向緩衝，修正兩個實測回報的
   bug）**：
   - **封頂式**：`表定下班時間 + 到班偏移量`（偏移量可為負）。到班偏移最多只遞延或提前寬限分鐘數
     的正常工時。
   - **累積式**（沿用既有的浮動午休邏輯，v1.6 改以「工時起算點」而非原始打卡時間為起算基準）：
     從工時起算點開始累積「表定工時 − 午休時長 − 當日已核准請假時數」（午休時長讀
     `lunch_start_time`／`lunch_end_time` 實際配置值，不硬編碼固定 1 小時），扣掉浮動午休後累積滿
     的那個時間點。若浮動後的午休窗已整段落在起算點之前（例如上午請假、下午銜接午休後才來
     上班），代表午休已經在請假期間內經過，不再重複扣除，直接從起算點累加到底。

   取兩者較早值：多數情境下封頂式較小（限制遲到的影響範圍），下午已請假、提早離開的情境則累積式
   較小（例如下午已請假 5 小時、09:02 上班、12:02 下班，累積式正確給出 12:02，不是早退；單靠封頂
   式算不出這件事）。

   **v1.5 修正了 v1.4 的一個真實回報 bug**：v1.4 只有累積式、沒有任何上限，會讓 09:23 上班／18:23
   下班這種輕微遲到被完整計滿 8 小時工時，也會讓 14:00 才到班的人正常工時一路累積到 23:00。
   **v1.6 又修正了一個真實回報 bug**：提早到班原本一律 clamp 為 0（午休不跟著提前），08:48 上班、
   12:48 下班誤算成 3.20 小時而非 3.00——這是使用者實測發現的行為變更：改動後，提早超過緩衝的
   時間不再算進工時，這是修正，不是回歸。
   *（歷史記錄：v1.2 曾經因為午休完全不浮動、只有累積式的前身，讓極晚到班的人「跳過午休」而
   白賺 1 小時工時；v1.3 引入浮動午休修正了那個問題，v1.5 補上封頂上限，v1.6 補上早到方向的
   對稱處理——浮動午休的機制本身仍然保留，只是偏移量現在雙向都有邊界了。）*
6. **秒數與判定粒度統一到分鐘**：工時計算前一律把打卡時間截斷到分鐘（`_floor_minute()`），避免
   09:02:40 上班、12:02:10 下班算出 2.99 小時而非直覺的 3.00 小時。**v1.6 起 `judge_status()`
   與非工作日的 `compute_overtime_eligible_start()` 也統一改以分鐘為粒度比較**——v1.5 只截斷了
   工時計算，遺漏了這兩處：前者導致 09:10:40 判遲到、09:10:00 判正常（同一分鐘因秒數不同判成
   不同結果）；後者導致假日打卡帶秒數時，申請剛好等於截斷後起算點的加班反而被自己的防呆擋下。
7. **加班前須有 30 分鐘休息**：加班要被認列，時數須從「正常工時結束時間 + 30 分鐘」才起算。這是
   政府規定正常班與加班之間須有合理休息的精神，而非固定寫死某個時鐘時間。**v1.6 新增**：加班
   時數計算會先扣除與表定午休重疊的部分再捨去到 30 分鐘，避免假日跨午休加班把休息時間也算成加班。
8. **早退（v1.6 起不設寬限）**：下班打卡時間早於「正常工時結束時間」即標記，**不套用任何緩衝**
   ——一天該做滿的工時就是要做滿到那一刻，沒有「差幾分鐘也算數」的容許誤差；判定式見
   `judge_early_leave()`。詳見下方「早退用獨立布林欄位」技術決策。
9. **未打下班卡（v1.5 新增衍生判定）**：有生效上班時間、無生效下班時間、且該日已早於今天時，
   讀取時衍生標記為 `is_missing_punch_out`，不新增欄位、不擴充 `status` 列舉值——原理與早退相同。
   **v1.6 修正**：狀態篩選「正常」會排除同時符合早退或未打下班卡的日子，避免篩選結果與畫面上的
   異常徽章互相矛盾。
10. **非工作日（週末／國定假日）沒有「正常工時」的概念**：打卡狀態記為 `holiday_work`，整段以
    實際打卡時間為起點（不套用提早緩衝墊高）、扣除午休後的在班時間都待認列為加班，沒有 30 分鐘
    緩衝（因為沒有正常班可言）。
11. **下班打卡超過「正常工時結束時間 + 1 小時」（v1.6 由固定 19:00 改為隨當日正常工時結束時間
    浮動）**：先完成下班打卡（出勤紀錄反映真實下班時間），再詢問這段時間是處理私人事務還是要
    申請加班，跟上述「加班可認列時數的起算點」是兩件事；完全依後端回傳的 `late_punch_out_threshold`
    判斷，不依賴瀏覽器真實時間。**v1.5 曾固定寫死「≥ 19:00」，實測回報：08:50 上班、18:50 下班
    已加班 30 分鐘卻不會跳出提示，19:05 下班卻一律跳出**——門檻與正常工時結束時間脫鉤是根因，
    v1.6 改用後端算出的動態門檻修正。選擇「處理私人事務」會把固定文字寫入當日出勤 `note` 欄位
    （見下方「當日出勤備註」技術決策），不再只是無法追蹤的互動提示。

#### 兩套午休邏輯：出勤浮動 vs. 請假固定（刻意的差異，非不一致的 bug）

上面的「浮動午休」只用在**出勤 `work_hours` 計算**（`attendance.py` 的
`_floating_lunch_window()`），偏移量可正可負（v1.6）。**§4.3 請假時數計算（`leave_hours.py`）
維持固定午休**：逐日交集時一律扣掉表定的 `lunch_start_time`／`lunch_end_time`，不套用任何
偏移量；但**工作時間窗本身**（v1.6 新增）改為套用同一組 `grace_period_minutes` 緩衝——
`[work_start − grace, lunch_start]` 與 `[lunch_end, work_end + grace]`，且緩衝只在整個請假
區間真正的頭尾兩端生效，多天請假中間仍維持表定時間（否則像「週五 09:00 到週一 18:00」這種
剛好卡整點的多天請假，會因為兩端各自被誤套用緩衝而多算 20 分鐘）。

**理由**：浮動午休的偏移量是從「實際 `punch_in_time`」算出來的，但請假期間根本沒有打卡
時間可供計算偏移——無法回答「如果這天有來上班，會是幾點上班」這個問題。與其為了統一而
發明一個不存在的假設打卡時間，不如讓請假時數的午休扣除維持最直觀的「依表定時間固定」；
但**工作時間窗的邊界**仍該給使用者跟出勤打卡一樣的容錯空間——實測回報：11:56 上班、17:56
下班的人請假 08:56–11:56 應為完整 3.00 小時，若窗口卡死在表定 09:00 會少算 4 分鐘（算出
2.93）。兩處計算依據不同的資料（一個有實際打卡時間可浮動午休、一個沒有只能固定午休），
得出的規則本就不完全相同，日後若看到出勤與請假的午休扣除方式不一樣，這是設計如此，不是
需要修的 bug；但兩者共用同一組緩衝設定值這件事，v1.6 起是一致的。

### 出勤異動顯示：join 查詢，不新增稽核表

`GET /api/attendance/changes` 把 `punch_requests`／`leave_requests` 兩張申請單表
`UNION ALL` 成統一時間軸（`source`、`status`、`submitted_at`、`reviewer_name`、`reviewed_at`、
`review_note`），依 `(user_id, 日期)` 分組回傳，而不是另建一張 `attendance_audit_log` 表。

**理由**：目前系統沒有、也不會有「繞過申請單直接覆蓋出勤」的路徑——每一筆 `attendances` 的
異動都能從對應的申請表以 `(user_id, punch_date)` 完整回推。稽核表在這個前提下只是衍生資料的
重複儲存，多一張表就多一條「寫入路徑漏寫 audit log」的失敗模式，而它能提供的資訊 join 查詢
已全部涵蓋。**若未來新增 admin 直接覆蓋出勤的功能，這個決策必須重新評估**：直接覆蓋沒有對應
申請單可回推「異動前後的值」，屆時必須改採獨立的稽核表方案。

**v1.5 更新**：這個「不落地衍生、join 查詢即時算出」的決策，現已從單純的「顯示異動時間軸」
擴大適用到出勤紀錄本身的生效值——見下方「出勤資料純衍生」技術決策。當初支撐這裡的理由
（沒有繞過申請單的覆蓋路徑、每筆異動都能完整回推）同樣是 v1.5 那個更大改動成立的前提。

**v1.6 新增 `has_changes` 標記**：只有已核准補打卡才會讓 `is_adjusted` 為真、在時間欄旁顯示
「已異動」，但待審核或已駁回的申請完全看不出來這天有異動過（實測回報：8/10 病假被駁回、8/17
補打卡待審核，兩天都看不出異動痕跡）。`attendance_effective.resolve_range()` 新增 `has_changes`
——不論狀態，只要當天存在補打卡或請假申請即為真，於日期旁另外標記，與 `is_adjusted` 的語意
分開：`is_adjusted` 回答「生效值真的被改動了嗎」，`has_changes` 回答「這天有異動申請嗎」，
兩者可以一真一假（待審核／駁回時 `has_changes` 真但 `is_adjusted` 假）。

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

`POST /api/exports/{kind}`（`kind` ∈ `employees`／`attendance`／`attendance-raw`／
`attendance-changes`／`room-bookings`）支援欄位勾選與篩選，預設回 JSON 預覽，`?format=xlsx`
回檔案下載。**刻意只做 `.xlsx` 不做 PDF**：PDF 產生器（ReportLab／WeasyPrint／fpdf2）都不內建
CJK 字型，正式環境的 Python 容器也沒有預裝中文字型，貿然實作會讓整份報表變成豆腐方塊；要修得
把一個 10MB+ 的 TTF 塞進 repo 並在部署容器註冊，為了一個展示用的匯出功能不划算。`openpyxl` 對
中文零字型相依，且「使用者自選欄位」在試算表裡是原生語意（欄就是欄），轉成 PDF 反而要自己
處理欄寬與換頁。

`manager` 角色匯出時，`department_id` 篩選在 service 層強制覆蓋為自己所屬部門
（`_scope_filters()`），不信任前端傳來的 filter 值；`employee` 角色由路由層 `require_roles()`
直接擋在外面。

**出勤相關匯出拆成三個獨立類型（v1.5，取代 v1.4 單一 `attendance` + `raw` 勾選框）**：

* `attendance`：生效出勤——欄位鍵直接對應 `attendance_effective.resolve_range()` 回傳的
  `effective_*`，即「實際算薪水」的版本。
* `attendance-raw`：原始打卡事實——不合併任何已核准申請，對應新增的
  `attendance_effective.resolve_raw_range()`。
* `attendance-changes`：申請異動紀錄——`attendance_repository.find_changes()` 的 UNION 查詢
  結果，補上申請人的 `employee_no`／`user_name`／`department_name`，並在 service 層組出
  「申請類型」「目標日期／時段」「申請內容」三個複合欄位（SQL 端不易表達清楚，改用純函式
  `_project_change_row()` 組裝）。

**為什麼拆成三個類型，而不是繼續用一個 `raw` 布林參數切換**：v1.4 的 `raw` 參數依賴
`original_punch_in_time`／`original_punch_out_time` 這兩個欄位——v1.5 出勤資料改為純衍生模型
後（見上方「出勤資料純衍生」），這兩欄本身就被移除了，`raw` 參數失去依附的資料來源，必須跟著
重新設計。三種資料的語意原本就不同（生效值／原始事實／申請單本身），拆成三個獨立類型也比一個
參數切換兩種欄位語意更清楚，`EXPORT_COLUMNS` 的欄位定義不需要再靠 `raw` 布林值動態改變表頭。

`manager` 的部門範圍限制透過 `ATTENDANCE_LIKE_KINDS`（`attendance`／`attendance-raw`／
`attendance-changes`）套用到三種出勤類型，不是只認 `kind == "attendance"` 這個字面值——新增
匯出類型時很容易漏掉這個既有的權限檢查點，改用集合成員檢查後，往後再新增出勤相關類型也不會
重蹈覆轍。

### 員工編號：資料庫序列，不接受前端傳入

`employee_no` 格式為 `EMP<年份><序號 3 碼>`（如 `EMP2026001`），在 `create_user()` 內與
`INSERT` 同一個交易用 `nextval('employee_no_seq')` 產生，不拆成「先查詢下一號、再組字串」兩步
——避免併發新增使用者時序號被搶走或重複。年份採展示虛擬時鐘的當下年份（`get_virtual_now()`），
與「全面覆蓋現在時間」的原則一致。Pydantic／驗證層完全不接受 `employee_no` 這個輸入欄位，
即使前端惡意夾帶也會被忽略。展示種子資料的 8 個帳號則直接在 `001_seed.sql` 寫死固定編號
（`EMP2026001`~`EMP2026008`），不吃 `employee_no_seq`——原因與歷史回填的固定亂數種子相同：
每次展示重置都要重新 `INSERT` 這 8 個帳號，若改用序列動態取號，編號會隨重置次數一直往上累加，
展示效果不穩定。

### 早退用獨立布林欄位，不擴充 `status` 列舉值

`attendances.is_early_leave` 是獨立的 `BOOLEAN` 欄位，不是把 `status` 列舉值擴充成
`early_leave` 或 `late_early_leave` 這類組合值。

**理由**：`status` 目前是 `normal`／`late`／`absent`／`holiday_work`／`on_leave` 的單一值，
同一天完全可能「既遲到又早退」（例如 09:25 遲到進、16:00 提早下班）。若把早退塞進同一個
`status` 欄位，只能二選一顯示——不是遲到被早退蓋掉，就是早退被遲到蓋掉，資訊必然遺失一半。
獨立布林欄位讓兩種狀態可以同時成立並同時呈現，前端在 `status` 徽章旁多顯示一顆「早退」徽章
即可（見 `AttendanceTable.jsx`／`TodayStatusCard.jsx`），不需要窮舉所有組合值。

判定式（`judge_early_leave()`）：下班打卡時間早於「正常工時結束時間」即標記為早退。

**v1.5 曾讓早退緩衝沿用上下班共用的 `grace_period_minutes`寬限，理由是「沒有證據顯示早退需要
跟遲到不同的容許誤差」——v1.6 由使用者親自澄清推翻了這個假設**：到班的遲到寬限、提早到班的
工時起算點是對的，但一天該做滿的工時（已含請假、補打卡調整後的當日應工時）沒有任何緩衝可言
——9:00 上班、17:55 下班不能算沒早退，一定要做到 18:00 整。早退判定與到班寬限是不同性質的
規則（前者問「工時做滿了嗎」，後者問「到班有沒有嚴重遲到」），不該共用同一組緩衝設定值，
`judge_early_leave()` 現在完全不接受 `grace_period_minutes` 參數。

**v1.5 更新**：`attendances.is_early_leave` 現在是「原始打卡」推導出的早退判定（見下方「出勤
資料純衍生」），API 回應另外會有 `effective_is_early_leave`——以生效後（已核准補打卡調整後）
的下班時間重新判定一次，兩者可能不同（例如原始打卡因為忘記打卡而顯示早退，補打卡核准更正後
就不再是早退）。畫面顯示一律用 `effective_is_early_leave`。

### 出勤資料純衍生：`attendances` 只保存原始打卡事實（v1.5）

v1.0–v1.4 一直採用「補打卡核准時直接 UPSERT 覆蓋 `attendances`」的模型：`upsert_attendance()`
的 `merge=True` 路徑把該日 `punch_in_time`／`punch_out_time`／`status`／`work_hours` 直接覆蓋成
申請單核准後的值。v1.4 為了在覆蓋之後還能知道「當天實際上有沒有打卡、打的是幾點」，另外新增了
`original_punch_in_time`／`original_punch_out_time` 兩個備份欄位，在 `merge=False`（實際打卡）
路徑寫入原始值、`merge=True`（核准覆蓋）路徑刻意不動這兩欄。

**v1.5 把這個方向整個反過來**：`attendances` 只保存原始打卡事實，補打卡與請假核准都**不再覆寫**
這張表——核准只更新申請單本身的狀態。出勤畫面看到的「生效」上下班時間／狀態／工時／早退，
全部由新增的 `backend/app/services/attendance_effective.py` 在讀取時 join 已核准的
`punch_requests`／`leave_requests` 即時算出，附加在 API 回應裡：

* `effective_punch_in_time` = 已核准補打卡的 `requested_in_time`，沒有則用原始 `punch_in_time`；
  下班時間同理。
* `effective_status`／`effective_work_hours`／`effective_is_early_leave`：以生效後的上下班時間
  重新跑一次遲到／工時／早退判定。
* `is_adjusted`：該日是否有已核准的補打卡或請假調整過生效值，供前端顯示「已異動」標示。
* 即使當天 `attendances` 完全沒有原始列（例如整天忘記打卡、直接核准「上下班都補」的申請），
  讀取時仍會正確合成生效值——不需要、也不應該為了「顯示」而在 `attendances` 留下對應的原始列。

**為什麼在已經上線一版（v1.4）之後決定整個反過來，而不是一開始就這樣設計**：最早的規格
（v1.0，見附錄 A 前身）就已經把「補打卡核准後 UPSERT 覆蓋」寫進 §4.2，當時的需求只問「這天
算不算遲到、工時多少」，沒有人要看修正前長什麼樣，覆蓋模型是當下最直接的做法。直到使用者
提出「匯出原始出勤資料」的需求，才發現覆蓋模型從根本上不支援這件事，v1.4 用備份欄位打了一個
補丁，但那是在既有的覆蓋模型上「多存一份」，方向與真正需要的（「原始為主、異動為輔」）正好
相反，而且補得不完整——`status`／`work_hours` 從來沒有對應的原始版本可還原。

**覆蓋模型的四個持續累積成本**（衍生資料落地儲存的通病，不是這個專案獨有）：

1. **漏更新會永久錯誤，而且從外觀看不出來**：這個專案已經踩過一次——v1.4 的半天假核准邏輯
   一開始「不觸碰當天出勤」，於是「先打卡被判遲到、事後補請上午假並核准」的紀錄永遠停在遲到，
   後來才補上 `_recalculate_existing_attendance()` 修回來。落地的衍生資料每多一條寫入路徑，
   就多一個這種漏洞；純衍生模型下這個問題結構性地不存在，因為根本沒有「寫入生效值」這個動作。
2. **上游輸入變動時沒有機制回頭重算**：管理者調整 `system_settings`（上下班時間、寬限分鐘、
   午休區間）、新增國定假日、或撤銷一筆核准，這些都會讓已覆蓋的歷史資料立刻過期，但沒有任何
   東西會去重算歷史資料。純衍生模型下這些全部自動正確，因為生效值每次讀取都是重新算出來的。
3. **重算範圍難界定**：一筆跨 5 天的請假核准要重算 5 天、一筆補打卡影響 1 天、撤銷一筆核准要
   還原 N 天——覆蓋模型下核准流程必須正確列舉受影響日期，漏一天就錯一天。
4. **多條寫入路徑要同步**：打卡、補卡核准、請假核准、曠職排程、歷史回填，覆蓋模型下每一條都
   要記得同步「生效值」；純衍生模型下只有打卡這一條路徑會寫 `attendances`，其餘都只碰申請單。

**代價（誠實記錄，純衍生模型不是沒有取捨）**：

* 分頁必須從 SQL 移到應用層——`get_my_records()` 改為先撈整個查詢範圍的原始列、解析出生效值、
  再切頁。以目前的資料量體（每人每月約 22 個工作日）沒有效能疑慮，但若未來要支援跨年份的大量
  歷史查詢，這裡需要重新評估。
* SQL 無法直接 `WHERE status = 'late'` 篩選生效狀態，篩選改在應用層對解析後的結果做。
* 讀取路徑變複雜：每次查詢都要多 join 兩張申請單表、重新跑一次判定函式，而不是直接讀一個
  已經算好的欄位。

`status`／`work_hours` 現在就是「原始打卡事實」本身，不再需要、也沒有「原始版本」這個額外概念
——`attendances` 這張表從一開始就只裝原始值，匯出模組的「匯出原始出勤資料」對應到獨立的
`attendance-raw` 匯出類型（見下方「匯出模組」一節），不再是同一個類型底下的勾選開關。

### 當日出勤備註：`attendances.note`（v1.6）

晚下班提示彈窗選擇「算作處理私人事務」時，`POST /api/attendance/today/note` 由伺服器端寫入
固定文字到當日出勤列，不接受前端傳入內容——目前不開放員工自行填寫原因（見「已知範圍限制」），
單純是把一個原本無法追蹤的互動提示，變成人資列印出勤紀錄時可以查核的紀錄。核准補打卡的
`upsert_attendance()` UPDATE 語句不包含 `note` 欄位，既有備註不會被後續打卡覆寫。

**為什麼不接受前端傳入文字**：一旦開放自由輸入，就要處理長度限制、內容審查、XSS 逃逸等一整套
輸入驗證，而目前唯一的使用情境（晚下班提示彈窗）並不需要員工自訂原因——固定文字已足夠人資
辨識「這天留晚是私人事務、非加班」。若日後真的需要員工自訂原因，那是一個獨立的功能擴充，
不該為了「順便支援」而在這裡先開一個目前用不到的輸入通道。

### 種子資料以業務規則驗證，不靠人工抽查（v1.6）

v1.4 與 v1.5 各自發生過一次同類事故：v1.4 的申請單審核時序矛盾（`created_at` 晚於
`reviewed_at`），v1.5 的種子加班申請起始時間早於系統自己剛加上的「加班最早可申請時間」——
兩次都是**手改種子資料裡的示範數字，事後才由使用者實測發現**，因為當時完全沒有測試在驗證
種子資料本身是否通過系統的業務規則。

v1.6 新增 `backend/tests/test_seed_business_rules.py`：不是抽查特定劇本（那是
`test_seed_data_consistency.py` 在做的事），而是**全表掃描**——把 `attendances`／
`leave_requests`／`overtime_requests` 每一筆種子與回填資料，都用正式的純函式（
`calculate_work_hours()`／`calculate_leave_hours()`／`calculate_overtime_hours()`／
`compute_overtime_eligible_start()`）重新算一次，斷言結果與寫入值一致，並檢查所有已審核
申請單的 `created_at < reviewed_at`。

**為什麼補測試才是根治，而不是再手改一次數字**：手改數字只解決當下發現的那一個具體案例，
下一次工時規則調整（例如本次 v1.6 的緩衝雙向化）又會讓另一批寫死的數字過期，形成同樣的
事故模式重複發生。全表掃描把「種子資料必須自洽」變成每次改動規則都會自動觸發的結構性防線
——這正是本批次（v1.6 批 C）新增此測試檔的直接原因。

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
- **處理私人事務的原因只有固定文字，不開放員工自行填寫**：`v1.6` 起選擇「算作處理私人事務」會
  把固定文字寫入當日出勤 `note` 欄位（見下方「當日出勤備註」技術決策），但目前不接受員工輸入
  自訂原因、也不開放事後修改——這是刻意的範圍限縮，若日後有這個需求，屬於獨立的小功能擴充。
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

### 已修正：Playwright e2e 測試用真實時鐘算日期，跟展示虛擬時鐘脫節（v1.6）

**歷史症狀**：`e2e/punchRequest.spec.js` 在 CI 與本機都開始穩定失敗——送出補打卡申請後，
畫面停在 `/requests/punch/new` 不會導回 `/requests`，`toHaveURL` 斷言逾時。一開始誤判為
剛做完的併發查詢效能優化拖慢了回應（見下方「效能優化」章節），實際用 `git checkout` 把
相關程式碼退回舊版重測，問題依然存在，才確認跟那次優化無關；用乾淨資料庫（`npm run
db:reset`）重跑後，畫面上的實際錯誤訊息其實是「補打卡日期不得為未來日期」。

**根因**：這是一套展示系統，「今天」由展示虛擬時鐘決定——固定鎖在 `db/seed/001_seed.sql`
的錨點 `DATE '2026-08-24'`，每次 `db:reset` 都會回到這個起點，不會參考這台機器的真實
日期（見上方「展示虛擬時鐘」設計）。但這個測試用 `new Date()`（真實系統時間）算「最近
一個工作日」當作補打卡目標日期，這個假設只在真實日期貼近 2026-08-24 附近時才會恰好落在
虛擬時鐘的過去；真實日期一旦持續往前走、超過這個固定錨點，算出來的目標日期就會變成
「相對於虛擬時鐘的未來」，被後端的未來日期防呆正常擋下——這不是程式邏輯壞掉，是測試
自己的日期假設從一開始就跟這套系統「不參考真實時鐘」的設計前提互相矛盾，只是延遲發作。

**修法**：`targetDate` 改以固定錨點 `new Date(2026, 7, 24)`（對應虛擬時鐘的重置起點）
往前推算最近工作日，不再讀真實系統時間，測試結果從此與執行當下的真實日期完全無關、
永遠可重現。

**教訓**：這套系統刻意用虛擬時鐘取代真實時間（見「可調展示虛擬時鐘」技術決策），任何
測試資料的日期計算都不該摻入 `new Date()` 這類讀真實時鐘的呼叫，即使當下看起來湊巧能過。

## 雲端部署

- **前端（Vercel）**：見 `frontend/vercel.json`，SPA 路由改寫規則。Root Directory 設為
  `frontend`（見下方「踩坑紀錄」，不要留在專案根目錄）。
- **後端（Render）**：見 `render.yaml`，`healthCheckPath` 指向 `/api/health`。
- **資料庫（Neon.tech）**：連線字串自動偵測是否為本機以啟用 SSL，詳見
  `db/migrations/README.md`。
- 正式環境（`NODE_ENV=production`）若 `CORS_ORIGINS` 未設定或為萬用字元 `*`，應用程式啟動時
  會直接終止，避免以不安全的設定上線（見 `backend/app/config/settings.py`）。

### 首次上線流程

以下所有 `<...>` 都是需要換成你自己實際值的佔位符，**絕不要把 JWT_SECRET、資料庫連線字串這類
機密值直接寫進任何會進版控的檔案**（`.env` 已被 `.gitignore` 排除，僅此檔可以放真實值）。

1. **推送原始碼到 GitHub**
   - 安裝並登入 [GitHub CLI](https://cli.github.com/)：`gh auth login --web`。
   - 若 repo 裡已經有 `.github/workflows/*.yml`（本專案有 CI），預設的 OAuth token 沒有
     `workflow` scope 會被拒絕推送，需先 `gh auth refresh -h github.com -s workflow` 補授權。
   - `gh repo create <repo-name> --public --source=. --remote=origin --push`。
2. **Neon（資料庫）**：建立專案，取得 **pooled connection string**（含 `?sslmode=require`）。
   本機執行一次 migrate／seed，讓正式庫有初始資料（`DATABASE_URL` 用環境變數暫時覆寫，
   不需要改動 `.env`）：
   ```bash
   DATABASE_URL="<neon-connection-string>" npm run db:migrate
   DATABASE_URL="<neon-connection-string>" npm run db:seed
   ```
3. **Render（後端）**：Dashboard → New → **Blueprint** → 選這個 repo（自動讀取根目錄的
   `render.yaml`）。手動填入其中標記 `sync: false` 的變數：
   - `DATABASE_URL`：上一步的 Neon 連線字串
   - `JWT_SECRET`：自行產生一組高強度亂數字串（例如 `openssl rand -base64 48`），
     **不要沿用任何文件、範例或先前部署裡出現過的值**
   - `CORS_ORIGINS`：先填任意佔位值，等第 4 步 Vercel 網址出來後回頭改（見下一點）
4. **Vercel（前端）**：Add New → Project → 選同一個 repo。
   - **Root Directory 設為 `frontend`**（見下方「踩坑紀錄」）。
   - Environment Variables 新增 `VITE_API_BASE_URL` = `https://<render 服務網址>/api`。
5. 回 Render 把 `CORS_ORIGINS` 改成 Vercel 給的正式網址（不要有結尾斜線），存檔觸發重新部署。
6. 用 `curl https://<render 服務網址>/api/health` 確認 `"database":"connected"`，再實際打開
   Vercel 網址走一次登入流程確認前後端與資料庫全部串通。

### CI／CD 的分工

- **CI**（測試）：`.github/workflows/ci.yml`，push／PR 時跑 pytest＋Vitest＋Playwright 三層測試。
- **CD**（部署）：刻意不另外寫 GitHub Actions 部署腳本——Vercel 與 Render 都原生支援「接上
  GitHub repo 後，push 到追蹤分支即自動建置部署」，這件事本身就是 CD，兩者疊加只會多一份要
  維護、卻沒有額外好處的建置流程。

### 踩坑紀錄

- **Vercel 誤判成「多服務」專案**：這是一個用 npm workspaces 的 monorepo（`frontend/`、
  `backend/` 並存），Vercel 匯入時可能因此判定要用 **Services**（一份 `vercel.json` 裡同時描述
  多個前後端服務的實驗性功能）並要求對應格式的設定檔。本專案不需要這個功能——後端本來就獨立
  部署在 Render，Vercel 只需要建置 `frontend/` 這一個 Vite 靜態站。解法是回歸 Vercel 標準的
  monorepo 做法：把 **Root Directory 設為 `frontend`**，讓 Vercel 把它當成單純的子目錄專案處理
  （見 [Vercel 官方 monorepo 文件](https://vercel.com/docs/monorepos)），不會再觸發多服務偵測。
  對應新增了 `frontend/vercel.json`（只含 SPA 的 rewrites 規則）；根目錄那份 `vercel.json`
  保留供日後若把 Root Directory 改回專案根目錄時使用，兩者不衝突。
- **Root Directory 改了，Build Command 沒跟著改**：Project Settings → Build and Deployment 的
  **Build Command** 若還殘留舊的 `npm install && npm run build --workspace frontend`（這是
  Root Directory 為專案根目錄時才需要的寫法，用來指定「只建置 frontend 這個 workspace」），
  會出現「`vite build` 本身成功印出 `dist/index.html` 等產物，Vercel 卻回報找不到 Output
  Directory」的詭異現象——因為 Root Directory 已經是 `frontend`，再疊加 workspace 路徑解析，
  兩者對不上。修法：把 Build Command 的 Override 關掉，讓 Vercel 使用 Vite 框架偵測到的預設
  建置指令；Output Directory 維持 `dist` 就好（相對於 Root Directory，不用再寫
  `frontend/dist`）。
- **GitHub CLI 的 OAuth token 預設沒有 `workflow` scope**：只要 repo 裡已經有
  `.github/workflows/*.yml`，第一次 `git push`／`gh repo create --push` 就會被 GitHub 拒絕
  （`refusing to allow an OAuth App to create or update workflow ... without workflow scope`），
  需要 `gh auth refresh -h github.com -s workflow` 補授權後才推得上去。
