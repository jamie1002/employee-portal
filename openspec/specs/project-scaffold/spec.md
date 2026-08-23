# project-scaffold

## Purpose

建立員工入口網站的專案骨架：npm workspaces monorepo 結構、容器化本機開發環境、資料庫連線與 SSL 自動偵測、統一錯誤處理、時區工具、健康檢查端點，以及以 Vite + React 19 + Tailwind CSS v4 建立的前端骨架，使開發者可在本機與雲端（Neon.tech / Render）之間以同一份程式碼運作。

## Requirements

### Requirement: Monorepo 結構與統一指令入口

系統 SHALL 以 npm workspaces 組織為 monorepo，並在 root `package.json` 提供統一的指令入口，使開發者不需切換目錄即可執行所有常用操作。

#### Scenario: 安裝相依套件

- **WHEN** 開發者在專案根目錄執行 `npm install`
- **THEN** `backend/` 與 `frontend/` 兩個 workspace 的相依套件皆被安裝，且僅在根目錄產生單一 `node_modules` 與 `package-lock.json`

#### Scenario: 統一指令可用

- **WHEN** 開發者在專案根目錄查詢可用指令
- **THEN** `dev`、`db:migrate`、`db:seed`、`db:reset`、`test`、`test:backend`、`test:frontend`、`test:e2e`、`lint` 全部存在且可執行

### Requirement: 容器化本機開發環境

系統 SHALL 提供 `docker-compose.yml`，一次啟動開發資料庫、獨立的測試資料庫與 pgAdmin，且資料在容器重啟後保留。

#### Scenario: 啟動容器

- **WHEN** 開發者執行 `docker compose up -d`
- **THEN** 開發用 PostgreSQL 16 監聽 `5432`、測試用 PostgreSQL 16 監聽 `5433`、pgAdmin 4 監聽 `5050`，三者皆通過 healthcheck

#### Scenario: 開發資料持久化

- **WHEN** 開發者執行 `docker compose restart` 後查詢開發資料庫
- **THEN** 先前寫入的資料仍然存在（開發資料庫掛載具名 volume）

#### Scenario: 測試資料庫不持久化

- **WHEN** 測試用 PostgreSQL 容器被移除並重建
- **THEN** 其資料不保留（測試資料庫使用 tmpfs 或匿名 volume），以確保測試環境永遠乾淨

### Requirement: 資料庫連線與 SSL 自動偵測

系統 SHALL 透過 `DATABASE_URL` 環境變數連線 PostgreSQL，並依連線目標自動決定是否啟用 SSL，使同一份程式碼可同時運作於本機 Docker 與 Neon.tech。

#### Scenario: 連線本機資料庫

- **WHEN** `DATABASE_URL` 指向 `localhost`、`127.0.0.1` 或 `postgres`
- **THEN** 連線設定的 `ssl` 為 `false`，連線成功建立

#### Scenario: 連線雲端資料庫

- **WHEN** `DATABASE_URL` 指向 Neon.tech 等外部主機
- **THEN** 連線設定為 `ssl: { rejectUnauthorized: false }`，連線成功建立

#### Scenario: 缺少必要環境變數

- **WHEN** 應用啟動時 `DATABASE_URL` 或 `JWT_SECRET` 未設定
- **THEN** 應用在啟動階段立即以清楚的繁體中文錯誤訊息終止，而非在第一個請求進來時才失敗

### Requirement: 統一錯誤處理與 PostgreSQL 錯誤碼轉譯

系統 SHALL 提供集中式錯誤處理 middleware，將預期內的資料庫衝突轉譯為正確的 HTTP 狀態碼，任何預期內的衝突都不得外洩成 500。

#### Scenario: 唯一約束違反

- **WHEN** 資料庫拋出錯誤碼 `23505`（unique violation）
- **THEN** API 回應 **409** 並附帶可讀的繁體中文訊息，回應內容不包含 SQL 語句或資料表結構

#### Scenario: 排除約束違反

- **WHEN** 資料庫拋出錯誤碼 `23P01`（exclusion violation）
- **THEN** API 回應 **409**

#### Scenario: 外鍵約束違反

- **WHEN** 資料庫拋出錯誤碼 `23503`（foreign key violation）
- **THEN** API 回應 **400**

#### Scenario: 未預期的錯誤

- **WHEN** 發生未被歸類的例外
- **THEN** API 回應 **500**，且回應內容不含堆疊追蹤；完整錯誤與堆疊僅寫入伺服器日誌

### Requirement: 台北時區推導工具

系統 SHALL 提供集中的時區工具，所有「今天是哪一天」的判斷皆經由此工具，禁止在各處硬編碼時區字串。

#### Scenario: 推導當前營業日

- **WHEN** 伺服器以 UTC 執行且當前 UTC 時間為某日 `23:30`（對應台北時間隔日 `07:30`）
- **THEN** 工具回傳的營業日為**台北時區的隔日**，而非 UTC 當日

#### Scenario: 時區來源可設定

- **WHEN** 環境變數 `APP_TIMEZONE` 未設定
- **THEN** 工具使用預設值 `Asia/Taipei`

### Requirement: 健康檢查端點

系統 SHALL 提供健康檢查端點，供本機驗證、CI 等待服務就緒與 Render 平台探測使用。

#### Scenario: 服務與資料庫正常

- **WHEN** 用戶端呼叫 `GET /api/health`
- **THEN** 回應 **200**，內容包含服務狀態、資料庫連線狀態與伺服器時間

#### Scenario: 資料庫不可用

- **WHEN** 資料庫連線失敗時呼叫 `GET /api/health`
- **THEN** 回應 **503**，內容明確指出資料庫不可用

### Requirement: 前端骨架與深色科技風設計 token

前端 SHALL 以 Vite + React 19 + Tailwind CSS v4 建立，並以 CSS-first 方式定義深色科技風設計 token。

#### Scenario: Tailwind v4 設定方式

- **WHEN** 檢視前端建置設定
- **THEN** Vite 設定引入 `@tailwindcss/vite` plugin，主 CSS 檔以 `@import "tailwindcss";` 匯入並以 `@theme` 定義 token；專案中**不存在** `tailwind.config.js`

#### Scenario: 設計 token 可用

- **WHEN** 元件使用強調色與底板色的 utility class
- **THEN** 樣式正確套用，色票來自 `@theme` 中定義的 Slate/Zinc 底板與 Neon Cyan 強調色

#### Scenario: 前端可啟動

- **WHEN** 開發者執行 `npm run dev`
- **THEN** Vite 開發伺服器於 `5173` 啟動，且透過代理或 `VITE_API_BASE_URL` 可存取後端 API
