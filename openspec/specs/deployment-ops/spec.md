# deployment-ops

## Purpose

定義部署所需的環境變數與設定檔、正式環境的 CORS 限制、CI 測試流程，以及專案說明文件的內容要求。

## Requirements

### Requirement: 環境變數與部署設定檔

專案 SHALL 提供完整的環境變數範例與 Vercel／Render 部署設定，使他人能依文件重現部署。

#### Scenario: 環境變數範例完整

- **WHEN** 檢視 `.env.example`
- **THEN** 涵蓋前後端全部所需變數，每一項附繁體中文說明與範例值，且**不含任何真實的密鑰或連線字串**

#### Scenario: 後端部署設定

- **WHEN** 檢視 `render.yaml`
- **THEN** 定義後端服務的建置與啟動指令、健康檢查路徑指向 `/api/health`，並列出所需環境變數（值留空由平台填入）

#### Scenario: 前端部署設定

- **WHEN** 檢視 `vercel.json`
- **THEN** 定義建置輸出目錄與 SPA 的路由改寫規則，使直接輸入子路徑網址不會回傳 404

#### Scenario: 雲端資料庫遷移說明

- **WHEN** 檢視 `db/migrations/README.md`
- **THEN** 說明如何對 Neon.tech 執行 migration 與 seed，包含連線字串格式與 SSL 注意事項

### Requirement: 生產環境的 CORS 設定

系統 SHALL 依環境變數限制允許的來源，正式環境不得使用萬用字元。

#### Scenario: 允許的來源可設定

- **WHEN** `CORS_ORIGINS` 設為以逗號分隔的多個網域
- **THEN** 這些來源的請求被允許，其他來源被拒絕

#### Scenario: 本機開發來源

- **WHEN** 本機開發環境
- **THEN** `http://localhost:5173` 為允許的來源

#### Scenario: 正式環境禁用萬用字元

- **WHEN** `NODE_ENV` 為 `production` 且 `CORS_ORIGINS` 未設定或設為 `*`
- **THEN** 應用啟動時以繁體中文錯誤訊息終止，而非以不安全的設定啟動

### Requirement: 持續整合流程

專案 SHALL 提供 GitHub Actions 工作流程，於 push 與 pull request 時執行完整測試。

#### Scenario: 資料庫服務

- **WHEN** CI 執行
- **THEN** 以 GitHub Actions 的 `services` 啟動 PostgreSQL，並在測試前執行 migration 與 seed

#### Scenario: 三層測試皆執行

- **WHEN** CI 執行
- **THEN** 依序執行後端 Vitest、前端 Vitest、前端 build 與 Playwright，任一失敗即整體失敗

#### Scenario: 共用測試 helper

- **WHEN** 檢視 CI 設定與本機測試設定
- **THEN** 兩者使用**同一套** migration、seed 與資料重置 helper，不存在只在 CI 使用的第二份實作

#### Scenario: 失敗時保留診斷資料

- **WHEN** Playwright 測試失敗
- **THEN** 以 `actions/upload-artifact` 上傳截圖與 trace 供事後檢視

#### Scenario: 不洩漏密鑰

- **WHEN** 檢視 CI 設定檔
- **THEN** 不含任何真實密鑰，測試用的 `JWT_SECRET` 等值為明顯的測試假值

### Requirement: 專案說明文件

專案 SHALL 提供 README，記錄架構、啟動步驟、技術決策與已知範圍限制。

#### Scenario: 本機啟動步驟可依循

- **WHEN** 他人依 README 的步驟操作
- **THEN** 能從全新環境完成 `docker compose up -d` → 安裝相依 → migration → seed → 啟動，並成功登入

#### Scenario: 技術決策有記錄

- **WHEN** 檢視 README 的技術決策章節
- **THEN** 記錄採用 Bearer Token 而非 HTTP-only Cookie 的理由與已知取捨、使用 `bcryptjs` 而非 `bcrypt` 的理由、以及場地預約採用資料庫排除約束的理由

#### Scenario: 已知範圍限制有記錄

- **WHEN** 檢視 README 的已知限制章節
- **THEN** 明確列出未實作的項目：假別配額管理、主管優先預約權限、跨日班別、申請單撤回、缺勤自動標記，並說明原因

#### Scenario: 展示帳號有記錄

- **WHEN** 檢視 README
- **THEN** 列出三組展示帳號與密碼，並說明登入頁提供一鍵代入按鈕
