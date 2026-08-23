# test-infrastructure

## Purpose

建立三層測試基礎設施（後端整合測試、前端元件測試、端到端測試），確保後端測試對真實 PostgreSQL 執行且與開發資料庫完全隔離、測試間資料零污染，並提供三套可獨立或一次執行的測試指令。

## Requirements

### Requirement: 測試資料庫與開發資料庫完全隔離

後端測試 SHALL 連線至獨立的測試資料庫，執行測試永遠不得影響開發資料。

#### Scenario: 測試連線目標

- **WHEN** 執行 `npm run test:backend`
- **THEN** 測試連線至 `TEST_DATABASE_URL`（本機為 port `5433` 的 `employee_portal_test`），而非開發用的 `DATABASE_URL`

#### Scenario: 誤指向開發資料庫時中止

- **WHEN** `TEST_DATABASE_URL` 未設定，或其解析後的資料庫名稱不以 `_test` 結尾
- **THEN** 測試在執行任何清空動作**之前**立即中止，並顯示繁體中文警告訊息

### Requirement: 測試間資料零污染

測試 SHALL 可以任意順序執行且結果一致，不得因前一個測試殘留的資料而失敗。

#### Scenario: 每個測試前重置資料

- **WHEN** 任一後端測試檔開始執行每個測試案例前
- **THEN** helper 執行 `TRUNCATE ... RESTART IDENTITY CASCADE` 清空全部業務資料表，並重新載入種子資料

#### Scenario: 序號重置

- **WHEN** 重置後插入第一筆資料
- **THEN** 其 `id` 為 `1`（`RESTART IDENTITY` 生效），使測試可對 id 做穩定斷言

#### Scenario: 亂序執行結果一致

- **WHEN** 以隨機順序執行整套後端測試
- **THEN** 測試結果與依序執行時完全相同

### Requirement: 後端整合測試打真實資料庫

後端測試 SHALL 對真實 PostgreSQL 執行，不得以記憶體假物件取代資料庫。

#### Scenario: 不使用資料庫 mock

- **WHEN** 檢視後端測試程式碼
- **THEN** 不存在對 `pg` 模組的 mock；所有查詢實際送達 PostgreSQL

#### Scenario: 資料庫未啟動時的提示

- **WHEN** 測試資料庫未啟動時執行 `npm run test:backend`
- **THEN** 顯示繁體中文提示，指引開發者先執行 `docker compose up -d`，而非拋出難以理解的連線逾時堆疊

### Requirement: 三層測試 runner 皆可獨立執行

專案 SHALL 提供後端整合測試、前端元件測試與端到端測試三套獨立可執行的指令。

#### Scenario: 後端測試指令

- **WHEN** 執行 `npm run test:backend`
- **THEN** Vitest 以 Node 環境執行 `backend/tests/` 下的測試，Supertest 可對 Express app 發送請求而不需實際監聽連接埠

#### Scenario: 前端測試指令

- **WHEN** 執行 `npm run test:frontend`
- **THEN** Vitest 以 jsdom 環境執行 `frontend/src/**/*.test.jsx`，React Testing Library 可正常渲染元件

#### Scenario: 端到端測試指令

- **WHEN** 執行 `npm run test:e2e`
- **THEN** Playwright 自動啟動前後端服務、等待健康檢查通過後執行 `e2e/` 下的測試，結束後關閉服務

#### Scenario: 全部測試一次執行

- **WHEN** 執行 `npm test`
- **THEN** 依序執行後端、前端測試，任一層失敗即以非零狀態碼結束
