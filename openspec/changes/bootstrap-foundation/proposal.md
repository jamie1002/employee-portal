## Why

專案目前是全新的 greenfield，只有一份 `SPEC.md`。後續五個 change（認證、打卡、申請單、場地預約、展示與部署）全部依賴一組共同的地基：monorepo 結構、容器化的 PostgreSQL、資料庫 schema、以及可重複執行的測試環境。

這個地基如果沒有一次做對，後面每個 change 都會被迫重做。特別是三件事必須在第一個 change 就鎖定：

1. **資料庫 schema 的型別與約束**（`SPEC.md` §5、§5.1、§5.2）—— `TIMESTAMPTZ`、`UNIQUE(user_id, punch_date)`、`EXCLUDE USING gist` 這些是後續 change 的正確性前提，事後補上會需要改寫已完成的 service 與測試。
2. **時區推導規則**（`SPEC.md` §5.1、§6.5）—— `punch_date` 用 UTC 或用台北時區，會讓打卡與補打卡的行為完全不同。
3. **測試資料庫隔離策略**（`SPEC.md` §6.6、§9）—— 若測試與開發共用同一個資料庫，第一次跑測試就會清空開發資料。

## What Changes

* 建立 npm workspaces monorepo 結構：`backend/`、`frontend/`、`db/`、`e2e/`，root `package.json` 作為統一指令入口。
* 建立 `docker-compose.yml`：開發用 PostgreSQL 16（5432）、**獨立的測試用 PostgreSQL 16（5433）**、pgAdmin 4（5050）。
* 撰寫 `db/migrations/001_init.sql`：`SPEC.md` §5 的全部 9 張資料表、型別規範、索引、觸發器、`btree_gist` 擴充與 `room_bookings` 排除約束。
* 撰寫 `db/seed/001_seed.sql`：部門、三組展示帳號、系統設定、四個場地，以及供展示用的出勤／請假／預約假資料。
* 建立 Express 5 應用骨架：`config/db.js`（pg Pool + SSL 自動偵測）、`AppError` 與 `errorHandler`（含 PostgreSQL 錯誤碼轉譯）、`GET /api/health`。
* 建立 Vite + React 19 + Tailwind v4 前端骨架與深色科技風設計 token。
* 建立三層測試基礎建設：後端 Vitest + Supertest（含資料庫重置 helper）、前端 Vitest + RTL、Playwright 設定。
* 建立 `.env.example` 與時區工具 `utils/datetime.js`。

## Capabilities

### New Capabilities

- `project-scaffold`: monorepo 結構、容器編排、環境變數管理、Express 與 React 應用骨架、錯誤處理與時區工具。
- `database-schema`: PostgreSQL 資料表定義、型別與時區規範、約束、索引、觸發器與種子資料。
- `test-infrastructure`: 測試資料庫隔離、資料重置 helper、三層測試 runner 設定。

### Modified Capabilities

（無，這是專案的第一個 change。）

## Impact

**新增檔案**

```
package.json                     .gitignore（已存在）      .env.example
docker-compose.yml               docs/IMPLEMENTATION_PLAN.md（已存在）
db/migrations/001_init.sql       db/seed/001_seed.sql
db/scripts/migrate.js            db/scripts/seed.js        db/scripts/reset.js
backend/package.json             backend/src/app.js        backend/src/server.js
backend/src/config/db.js         backend/src/config/env.js
backend/src/middleware/errorHandler.js                     backend/src/utils/AppError.js
backend/src/utils/datetime.js    backend/src/routes/health.routes.js
backend/vitest.config.js         backend/tests/helpers/db.js
backend/tests/health.test.js     backend/tests/schema.test.js
frontend/package.json            frontend/vite.config.js   frontend/index.html
frontend/src/main.jsx            frontend/src/App.jsx      frontend/src/index.css
frontend/vitest.config.js        frontend/src/test/setup.js
e2e/playwright.config.js
```

**相依套件**：新增 §2.5 鎖定版本表中的全部套件。

**後續影響**：`auth-and-rbac` 起的所有 change 皆建構於此地基之上；`db/migrations/` 之後只新增編號遞增的檔案，不修改 `001_init.sql`。
