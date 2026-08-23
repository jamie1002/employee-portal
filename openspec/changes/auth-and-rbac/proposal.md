## Why

地基完成後，所有業務模組都需要先知道「你是誰、你能做什麼」。`SPEC.md` §3 的 RBAC 矩陣、§6.1 點名的首次登入密碼修改機制、§7.1 的一鍵代入測試帳號、§7.2 的冷啟動喚醒橫幅，全部集中在認證這一層。

`SPEC.md` §6.1 特別標記首次登入密碼修改是「已知會卡死」的坑：後端更新密碼 API 必須同時正確寫入 `password_hash` 與 `is_first_login = false`，任何一半沒寫成功，使用者就會被永遠困在改密碼頁面 —— 而這對一個給面試官點開就用的作品集是致命的。

冷啟動橫幅（§7.2）也放在這個 change，因為它是 axios 攔截器層級的功能，必須在第一個真正會發 API 請求的頁面（登入頁）出現時就已就位。

## What Changes

* 後端新增認證端點：`POST /api/auth/login`、`GET /api/auth/me`、`POST /api/auth/change-password`。
* 後端新增權限 middleware：`authenticate`（Bearer token 解析）、`authorize(...roles)`、`assertSameDepartment`、`assertNotSelfReview`。
* 密碼以 `bcryptjs` 驗證與雜湊；JWT 以 `jsonwebtoken` 簽發，payload 僅含 `{ id, role, department_id }`。
* 前端新增 `AuthContext`、`ProtectedRoute`、`RoleGate`、登入頁（含三顆一鍵代入按鈕）、強制改密碼頁、應用外框（側邊導覽 + 頂部列）。
* 前端 axios instance：附帶 token、401 自動登出、**逾時 3 秒顯示冷啟動喚醒橫幅**。
* Playwright 端到端測試：`SPEC.md` §9.2 驗收情境 1（首次登入改密碼）。

## Capabilities

### New Capabilities

- `authentication`: 登入、取得當前使用者、修改密碼、JWT 簽發與驗證、首次登入強制流程。
- `authorization`: 角色權限中介層、部門範圍限制、禁止自審規則。
- `frontend-shell`: 前端認證狀態管理、路由守衛、登入與改密碼頁面、一鍵代入測試帳號、冷啟動喚醒橫幅。

### Modified Capabilities

（無，本 change 僅新增能力。）

## Impact

**新增檔案（後端）**

```
backend/src/routes/auth.routes.js          backend/src/controllers/auth.controller.js
backend/src/services/auth.service.js       backend/src/repositories/user.repository.js
backend/src/middleware/authenticate.js     backend/src/middleware/authorize.js
backend/src/utils/jwt.js                   backend/src/validators/auth.schema.js
backend/tests/auth.login.test.js           backend/tests/auth.changePassword.test.js
backend/tests/authorize.test.js
```

**新增檔案（前端）**

```
frontend/src/api/client.js                 frontend/src/api/auth.api.js
frontend/src/context/AuthContext.jsx       frontend/src/components/ProtectedRoute.jsx
frontend/src/components/RoleGate.jsx       frontend/src/components/ColdStartBanner.jsx
frontend/src/components/AppShell.jsx       frontend/src/pages/LoginPage.jsx
frontend/src/pages/ChangePasswordPage.jsx  frontend/src/pages/DashboardPage.jsx（佔位）
frontend/src/routes.jsx
frontend/src/pages/LoginPage.test.jsx      frontend/src/components/ColdStartBanner.test.jsx
e2e/auth.spec.js
```

**修改檔案**：`backend/src/app.js`（掛載 auth 路由）、`frontend/src/App.jsx`（改為路由容器）。

**後續影響**：`attendance-punch` 起的所有模組皆掛在 `authenticate` 之後；`authorize` 與 `assertSameDepartment` 由 `requests-workflow` 大量複用。
