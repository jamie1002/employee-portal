## Why

前五個 change 完成後，系統功能齊備但還不是一個「可以丟給面試官點開」的作品集。這個 change 補上最後一哩：

* **員工與部門管理**（`SPEC.md` §3 系統管理列）—— 這是 RBAC 矩陣中唯一尚未實作的模組，也是建立帳號時觸發通知信的地方。
* **SMTP 容錯**（§6.4）—— 未設定 SMTP 時必須以 `console.log` 模擬發信並讓帳號建立正常完成，不得中斷 API。
* **一鍵重置展示資料**（§7.3）—— 訪客把資料玩亂之後，管理者能一鍵回到乾淨狀態。這是公開展示系統的必需品，否則作品集用幾天就會變成一堆垃圾資料。
* **雲端部署設定與 CI**（§8 Phase 5、§9.4）—— `render.yaml`、`vercel.json`、Neon 遷移腳本、GitHub Actions。
* **README**（§2.4、§9）—— 記錄架構與技術取捨（尤其是 Bearer Token 而非 Cookie 的理由、以及本專案明確不做的範圍）。

## What Changes

* 後端新增員工管理端點：`admin` 的 CRUD、`manager` 的部門成員檢視。
* 後端新增部門管理端點（`admin`）。
* 後端新增 `POST /api/demo/reset`（`admin`）：單一交易內清空並重載示範資料。
* 建立容錯的 mailer 模組：SMTP 未設定或發送失敗皆不中斷 API。
* 建立 `render.yaml`、`vercel.json`、`.env.example` 完整化、Neon 遷移執行說明。
* 建立 GitHub Actions CI：postgres service → migration + seed → 後端 Vitest → 前端 Vitest → build → Playwright，失敗時上傳截圖與 trace。
* 撰寫 README：架構說明、本機啟動步驟、技術決策與取捨、已知範圍限制。

## Capabilities

### New Capabilities

- `user-management`: 員工帳號的建立、修改、刪除、查詢，以及部門管理與部門成員檢視。
- `email-notification`: 通知信發送與 SMTP 未設定／失敗時的容錯行為。
- `demo-data-reset`: 一鍵重置展示資料。
- `deployment-ops`: 雲端部署設定、環境變數範例、CI 流程與專案說明文件。

### Modified Capabilities

（無。本 change 不改變前五個 change 已定義的對外行為。）

## Impact

**新增檔案（後端）**

```
backend/src/routes/user.routes.js              backend/src/routes/department.routes.js
backend/src/routes/demo.routes.js
backend/src/controllers/user.controller.js     backend/src/controllers/department.controller.js
backend/src/controllers/demo.controller.js
backend/src/services/user.service.js           backend/src/services/demo.service.js
backend/src/services/mailer.service.js
backend/src/repositories/department.repository.js
backend/src/validators/user.schema.js
backend/tests/user.management.test.js          backend/tests/mailer.test.js
backend/tests/demo.reset.test.js
```

**新增檔案（前端）**

```
frontend/src/api/users.api.js                  frontend/src/api/demo.api.js
frontend/src/pages/admin/UserManagementPage.jsx
frontend/src/pages/admin/DepartmentPage.jsx
frontend/src/pages/manager/TeamPage.jsx
frontend/src/components/DemoResetButton.jsx
frontend/src/components/DemoResetButton.test.jsx
```

**新增檔案（部署與文件）**

```
render.yaml            vercel.json            README.md
.github/workflows/ci.yml
db/migrations/README.md（Neon 遷移執行說明）
```

**修改檔案**：`backend/src/app.js`、`frontend/src/routes.jsx`、`AppShell.jsx`、`.env.example`。
