# frontend-shell

## Purpose

定義員工入口網站的前端應用外殼，涵蓋認證狀態管理、路由守衛與首次登入強制導向、一鍵代入測試帳號、冷啟動喚醒橫幅，以及依角色顯示的應用外框與科技風視覺，確保前端登入體驗一致且與後端授權狀態同步。

## Requirements

### Requirement: 前端認證狀態管理

前端 SHALL 以 `AuthContext` 集中管理登入狀態、token 與當前使用者資訊，並在重新整理頁面後自動還原登入狀態。

#### Scenario: 登入後保存狀態

- **WHEN** 使用者登入成功
- **THEN** token 寫入 `localStorage`，`AuthContext` 中的使用者資訊更新，後續 API 請求自動帶上 `Authorization` 標頭

#### Scenario: 重新整理後還原

- **WHEN** 已登入使用者重新整理頁面
- **THEN** 前端以 `localStorage` 中的 token 呼叫 `GET /api/auth/me` 還原狀態，還原期間顯示載入中狀態而非閃現登入頁

#### Scenario: Token 失效自動登出

- **WHEN** 任一 API 回應 **401**
- **THEN** 前端清除 `localStorage` 中的 token、重置 `AuthContext`，並導向登入頁

#### Scenario: 登出

- **WHEN** 使用者點擊登出
- **THEN** token 從 `localStorage` 移除，並導向登入頁

### Requirement: 路由守衛與首次登入強制導向

前端 SHALL 阻擋未登入者存取受保護頁面，並在 `is_first_login` 為 `true` 時強制導向修改密碼頁。

#### Scenario: 未登入存取受保護頁面

- **WHEN** 未登入者直接輸入受保護頁面的網址
- **THEN** 導向登入頁

#### Scenario: 首次登入強制導向

- **WHEN** 使用者登入後其 `is_first_login` 為 `true`
- **THEN** 無論目標頁面為何，一律導向 `/change-password`

#### Scenario: 首次登入者無法繞過

- **WHEN** `is_first_login` 為 `true` 的使用者手動輸入其他受保護頁面網址
- **THEN** 仍被導回 `/change-password`

#### Scenario: 改完密碼解除限制

- **WHEN** 使用者完成密碼修改
- **THEN** `AuthContext` 中的 `is_first_login` 更新為 `false`，使用者被導向儀表板且可自由存取其他頁面

#### Scenario: 角色不足的頁面

- **WHEN** `employee` 存取僅供 `admin` 的管理頁面
- **THEN** 顯示無權限提示或導回儀表板，且不發出該頁面的 API 請求

### Requirement: 一鍵代入測試帳號

登入頁 SHALL 提供三顆快速登入按鈕，點擊後自動填入對應帳密並執行登入，降低訪客體驗門檻。

#### Scenario: 管理者按鈕

- **WHEN** 點擊「👑 管理者 Admin」按鈕
- **THEN** 帳號欄位填入 `admin@demo.com`、密碼欄位填入 `Admin123!`，並自動送出登入

#### Scenario: 主管按鈕

- **WHEN** 點擊「👔 部門主管 Manager」按鈕
- **THEN** 帳號欄位填入 `manager@demo.com`、密碼欄位填入 `Manager123!`，並自動送出登入

#### Scenario: 員工按鈕

- **WHEN** 點擊「💻 一般員工 Employee」按鈕
- **THEN** 帳號欄位填入 `employee@demo.com`、密碼欄位填入 `Employee123!`，並自動送出登入

#### Scenario: 送出期間防重複點擊

- **WHEN** 登入請求進行中再次點擊任一按鈕
- **THEN** 不重複送出請求，按鈕呈現載入中狀態

### Requirement: 冷啟動喚醒橫幅

前端 SHALL 在任一 API 請求超過 3 秒未回應時，於畫面頂部顯示帶進度動畫的喚醒提示橫幅，並在請求結束後自動移除。

#### Scenario: 逾時顯示

- **WHEN** 任一 API 請求發出後 3 秒仍未回應
- **THEN** 畫面頂部顯示橫幅，文字為「系統正在喚醒雲端伺服器（預計需 20~30 秒），請稍候...」並帶有進度動畫

#### Scenario: 回應後移除

- **WHEN** 觸發橫幅的請求完成（無論成功或失敗）
- **THEN** 橫幅自動消失

#### Scenario: 快速回應不顯示

- **WHEN** API 請求在 3 秒內回應
- **THEN** 橫幅從未出現

#### Scenario: 多個並行請求

- **WHEN** 同時有多個請求皆超過 3 秒
- **THEN** 畫面上僅顯示**一個**橫幅；待全部相關請求結束後才移除

### Requirement: 應用外框與科技風視覺

前端 SHALL 提供統一的應用外框，包含側邊導覽與頂部列，導覽項目依當前使用者角色顯示。

#### Scenario: 導覽項目依角色顯示

- **WHEN** 以 `employee` 身分檢視應用外框
- **THEN** 側邊導覽不顯示「系統管理」與「審核中心」等僅限主管或管理者的項目

#### Scenario: 管理者導覽

- **WHEN** 以 `admin` 身分檢視應用外框
- **THEN** 側邊導覽顯示全部功能項目，包含員工管理與系統設定

#### Scenario: 視覺風格一致

- **WHEN** 檢視任一頁面
- **THEN** 配色來自 `@theme` 定義的深色底板與 Neon Cyan 強調色 token，不存在硬編碼的色碼字串
