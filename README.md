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
├── backend/          Express API（routes → controllers → services → repositories）
├── frontend/         React + Vite SPA
├── db/               migration、seed 與 db/scripts（migrate.js／seed.js／reset.js）
├── e2e/               Playwright 端對端測試
├── .github/workflows/ GitHub Actions CI
├── render.yaml        後端（Render）部署設定
├── vercel.json         前端（Vercel）部署設定
└── docker-compose.yml  本機開發與測試用 PostgreSQL
```

以 npm workspaces 管理 `backend`、`frontend` 兩個子套件，根目錄 `package.json` 提供跨套件的
`dev` / `test` / `db:*` 指令。

### 技術棧

- **後端**：Node.js、Express 5、`pg`（原生 SQL，無 ORM）、Zod（驗證）、`jsonwebtoken`、`bcryptjs`、
  `pino`（結構化日誌）、`nodemailer`（容錯發信）。
- **前端**：React 19、Vite、React Router 7、Tailwind CSS、axios。
- **資料庫**：PostgreSQL 16，`btree_gist` 延伸模組供場地預約的排除約束使用。
- **測試**：Vitest（後端／前端單元與整合測試）、Playwright（端對端測試）。

### 部署拓撲

```
使用者瀏覽器
    │
    ▼
Vercel（frontend，靜態 SPA）
    │  fetch /api/*
    ▼
Render（backend，Express API，免費方案會冷啟動）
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

# 3. 安裝相依套件（根目錄，npm workspaces 會一併安裝 backend / frontend）
npm install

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

### `bcryptjs` 而非 `bcrypt`

`bcrypt` 是原生模組，需要 `node-gyp` 編譯，在 Windows 開發環境與部分雲端建置環境（如 Render 的
免費方案建置容器）容易因缺少編譯工具鏈而安裝失敗。`bcryptjs` 是純 JavaScript 實作，無需編譯、
跨平台行為一致，代價是雜湊速度略慢於原生模組——對本專案的使用者規模（展示用途，非高併發登入）
這個差異可忽略，換來的是「在任何人的機器上 `npm install` 都能成功」的可靠性。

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

原則是「存 UTC、算用台北、顯示用台北」（見 `backend/src/utils/datetime.js`）：資料庫一律以
`TIMESTAMPTZ`（UTC）儲存；任何「今天是哪一天」「是否遲到」等業務判斷，一律先透過集中的時區工具
（`getBusinessDate()` / `toTaipei()`，內部使用 `Intl.DateTimeFormat` 搭配 `APP_TIMEZONE`，預設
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
（見 `attendance.service.js` 的 `calculateWorkHours()`）。核心規則：

1. **午休固定扣除**：每天 12:00–13:00（台北時區）自動從工時扣除，不論上下班時間為何。
2. **正常工時結束時間是浮動的，跟著實際上班時間走**：從實際 `punch_in_time` 開始累積「表定工時
   − 1 小時午休」（預設 09:00–18:00 → 8 小時，跟著 `system_settings` 連動，不寫死 8），累積滿的
   那個時間點就是當天的正常工時結束時間。例：09:10 上班（寬限內仍判定正常）→ 正常工時結束於
   18:10（09:10–12:00 的 2h50m ＋ 13:00–18:10 的 5h10m）。
3. **加班前須有 30 分鐘休息**：加班要被認列，時數須從「正常工時結束時間 + 30 分鐘」才起算——沿
   用上例即為 18:40。這是政府規定正常班與加班之間須有合理休息的精神，而非固定寫死某個時鐘時間。
4. **非工作日（週末／國定假日）沒有「正常工時」的概念**：打卡狀態記為 `holiday_work`，整段扣除
   午休後的在班時間都待認列為加班，沒有 30 分鐘緩衝（因為沒有正常班可言）。
5. **下班打卡超過 19:00** 是另一個獨立、固定的機制：前端彈窗請員工說明是處理私人事務還是要申請
   加班，跟上述「加班可認列時數的起算點」是兩件事，不隨個人彈性工時浮動。

## 已知範圍限制

以下項目經評估後**刻意不實作**，原因如下：

- **假別配額自訂**：特別休假／事假／病假／公假的配額公式（勞基法第 38 條與曆年制）寫死在
  `leaveQuota.service.js` 的純函式中，不開放 `admin` 於後台調整數字。若企業有優於法定基準的
  配額政策，需要修改程式碼，這是刻意的簡化（配額規則本就該以法規為準，不該讓每個 admin 各自
  定義出不一致的基準）。
- **主管優先預約權限**：`SPEC.md` §3 的權限矩陣提到但未定義具體語意（是插隊？是保留時段？還是
  可覆蓋他人預約？）。在規格明確前不揣測實作——揣測錯誤的成本高於未實作。
- **跨日班別**：資料模型是單一 `punch_date` 對應一天的打卡紀錄，夜班跨越午夜需要不同的資料模型，
  超出目前範圍。
- **申請單撤回**：使用者可重新提出申請，避免引入「已審核後撤回」的狀態機複雜度；但同一天的補
  打卡若已有待審或已核准的申請，會被擋下重複申請（見下方技術決策）。
- **加班報表檔案匯出**：`SPEC.md` §3 提到「匯出報表」，但檔案匯出需引入額外套件並決定欄位格式、
  編碼（Windows 上的 CSV 中文編碼是經典坑）與瀏覽器下載處理，工作量不小而展示價值有限。已改為
  提供加班時數的彙總查詢，同樣能展現資料聚合能力。
- **下班打卡逾時原因不落地儲存**：下班打卡超過 19:00 會彈窗詢問「處理私人事務」或「申請加班」，
  但選擇「處理私人事務」時不會把原因文字寫進資料庫（沒有對應欄位、也沒有下游報表需求），純粹是
  互動提示，不影響 `work_hours` 計算。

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
`backend/src/jobs/demoAutoReset.js`。

## 測試

三層測試共用同一套 migration／seed／resetDatabase helper（`backend/tests/helpers/db.js`、
`db/scripts/*.js`），本機與 CI 執行方式完全一致。

```bash
# 後端：Vitest（單元＋整合測試，含 supertest 打 API）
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

## 雲端部署

- **前端（Vercel）**：見 `vercel.json`，建置輸出目錄為 `frontend/dist`，並設定 SPA 路由改寫規則。
- **後端（Render）**：見 `render.yaml`，`healthCheckPath` 指向 `/api/health`。
- **資料庫（Neon.tech）**：連線字串自動偵測是否為本機以啟用 SSL，詳見
  `db/migrations/README.md`。
- 正式環境（`NODE_ENV=production`）若 `CORS_ORIGINS` 未設定或為萬用字元 `*`，應用程式啟動時
  會直接終止，避免以不安全的設定上線（見 `backend/src/config/env.js`）。
