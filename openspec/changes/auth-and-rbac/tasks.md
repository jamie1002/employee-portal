## 1. 後端：JWT 與密碼工具

- [x] 1.1 建立 `backend/src/utils/jwt.js`：`signToken(payload)` 與 `verifyToken(token)`，密鑰讀自 `JWT_SECRET`、效期讀自 `JWT_EXPIRES_IN`（預設 `8h`）
- [x] 1.2 payload 僅放 `{ id, role, department_id }`，**不得**放入 `is_first_login`（見 design 決策 2）
- [x] 1.3 建立 `backend/src/utils/password.js`：以 `bcryptjs` 封裝 `hashPassword()`（salt rounds 10）與 `comparePassword()`

## 2. 後端：使用者查詢層

- [x] 2.1 建立 `backend/src/repositories/user.repository.js`：`findByEmail()`（電子郵件比對不分大小寫，使用 `LOWER(email) = LOWER($1)`）、`findById()`、`updatePassword()`
- [x] 2.2 所有查詢的 `SELECT` 明確列出欄位，**永不 `SELECT *`**，確保 `password_hash` 不會意外流入 API 回應
- [x] 2.3 `updatePassword()` 以**單一 UPDATE 語句**同時設定 `password_hash` 與 `is_first_login = false`，並 `RETURNING id, is_first_login`

## 3. 後端：認證服務與端點

- [x] 3.1 建立 `backend/src/validators/auth.schema.js`：以 `zod` 定義 login 與 change-password 的請求 schema（新密碼至少 8 碼且同時含英文字母與數字）
- [x] 3.2 建立 `backend/src/services/auth.service.js`：`login()` 查無帳號與密碼錯誤皆拋出**相同**的 401 `AppError`
- [x] 3.3 `auth.service.js` 的 `changePassword()`：驗證舊密碼 → 檢查新密碼不得與舊密碼相同 → 呼叫 `updatePassword()` → 斷言影響列數為 1，否則拋 500
- [x] 3.4 建立 `backend/src/controllers/auth.controller.js` 與 `backend/src/routes/auth.routes.js`：`POST /api/auth/login`、`GET /api/auth/me`（需 authenticate）、`POST /api/auth/change-password`（需 authenticate）
- [x] 3.5 `GET /api/auth/me` 一律**從資料庫即時讀取** `is_first_login`，不從 token 推斷
- [x] 3.6 於 `backend/src/app.js` 掛載 auth 路由

## 4. 後端：授權中介層

- [x] 4.1 建立 `backend/src/middleware/authenticate.js`：解析 `Authorization: Bearer <token>`，驗證簽章與效期，查詢資料庫確認使用者仍存在，設定 `req.user`；任何失敗一律 401
- [x] 4.2 建立 `backend/src/middleware/authorize.js` 的 `authorize(...roles)`：角色不符回 403
- [x] 4.3 於同檔加入 `assertSameDepartment(getTargetUserId)`：`admin` 直接放行；`manager` 比對部門，不同或目標部門為 `NULL` 一律 403
- [x] 4.4 於同檔加入 `assertNotSelfReview(getOwnerId)`：申請人等於當前使用者時回 403（`admin` 亦適用）
- [x] 4.5 確認所有受保護路由的中介層順序為 `authenticate` → `authorize` → 其他檢查

## 5. 測試：認證

- [x] 5.1 `backend/tests/auth.login.test.js`：正確帳密回 200，回應含 token 與使用者資訊且**不含** `password_hash`
- [x] 5.2 密碼錯誤回 401
- [x] 5.3 帳號不存在回 401，且訊息與密碼錯誤情境**字串完全相同**
- [x] 5.4 缺少 `email` 或 `password` 回 400
- [x] 5.5 以大寫電子郵件登入成功（大小寫不敏感）
- [x] 5.6 解碼 token 驗證 payload 僅含 `id`、`role`、`department_id` 與標準時間欄位
- [x] 5.7 以偽造簽章的 token 呼叫 `/me` 回 401；以人工簽發的過期 token 呼叫 `/me` 回 401
- [x] 5.8 `GET /api/auth/me` 未帶 token 回 401；`Authorization` 格式錯誤（缺 `Bearer ` 前綴）回 401
- [x] 5.9 token 有效但使用者已從資料庫刪除 → 回 401

## 6. 測試：修改密碼（SPEC §6.1 重點防線）

- [x] 6.1 `backend/tests/auth.changePassword.test.js`：修改成功回 200
- [x] 6.2 修改後直接查資料庫，確認 `password_hash` 已變更**且** `is_first_login` 為 `false`
- [x] 6.3 修改後以舊密碼登入 → 401
- [x] 6.4 修改後以新密碼登入 → 200，且回傳的 `is_first_login` 為 `false`
- [x] 6.5 舊密碼錯誤 → 401，且資料庫中的 `password_hash` 未變更
- [x] 6.6 新密碼少於 8 碼 → 400；新密碼僅有英文字母無數字 → 400
- [x] 6.7 新密碼與目前密碼相同 → 400
- [x] 6.8 未帶 token → 401

## 7. 測試：授權

- [x] 7.1 `backend/tests/authorize.test.js`：以測試專用路由驗證 `authorize('admin')` 對 employee 回 403、對 admin 放行
- [x] 7.2 `authorize('admin', 'manager')` 對 manager 放行
- [x] 7.3 未帶 token 存取同時套用 `authenticate` 與 `authorize` 的路由 → 回 **401 而非 403**（驗證中介層順序）
- [x] 7.4 `assertSameDepartment`：manager 對同部門成員放行、對跨部門成員回 403、對 `department_id` 為 `NULL` 的成員回 403、admin 一律放行
- [x] 7.5 `assertNotSelfReview`：對自己的資源回 403，admin 對自己的資源同樣回 403

## 8. 前端：API 客戶端與冷啟動橫幅

- [x] 8.1 建立 `frontend/src/api/client.js`：axios instance，`baseURL` 讀自 `VITE_API_BASE_URL`
- [x] 8.2 request 攔截器：自動附加 `Authorization: Bearer <token>`（token 取自 `localStorage`）
- [x] 8.3 response 攔截器：回應 401 時清除 token、重置認證狀態並導向登入頁
- [x] 8.4 實作**進行中請求集合**：每個請求註冊 3 秒計時器，逾時將其加入「緩慢請求集合」；response 與 error 攔截器皆須清除計時器並移除該請求
- [x] 8.5 建立 `frontend/src/components/ColdStartBanner.jsx`：緩慢請求集合非空時顯示，文字「系統正在喚醒雲端伺服器（預計需 20~30 秒），請稍候...」，含進度動畫；集合清空才隱藏
- [x] 8.6 建立 `frontend/src/api/auth.api.js`：`login()`、`getMe()`、`changePassword()`

## 9. 前端：認證狀態與路由守衛

- [x] 9.1 建立 `frontend/src/context/AuthContext.jsx`：管理 `user`、`token`、`isLoading`；提供 `login()`、`logout()`、`refreshUser()`
- [x] 9.2 應用啟動時若 `localStorage` 有 token，呼叫 `GET /api/auth/me` 還原狀態；還原期間 `isLoading` 為 `true`，畫面顯示載入中而非閃現登入頁
- [x] 9.3 建立 `frontend/src/components/ProtectedRoute.jsx`：未登入導向 `/login`；`user.is_first_login` 為 `true` 時**強制導向** `/change-password`（`/change-password` 本身除外）
- [x] 9.4 建立 `frontend/src/components/RoleGate.jsx`：角色不足時不渲染內容且不發出該區塊的 API 請求
- [x] 9.5 建立 `frontend/src/routes.jsx` 並改寫 `App.jsx` 為路由容器

## 10. 前端：頁面

- [x] 10.1 建立 `frontend/src/pages/LoginPage.jsx`：深色科技風登入表單、錯誤訊息顯示、送出中狀態
- [x] 10.2 加入三顆一鍵代入按鈕（👑 管理者 / 👔 部門主管 / 💻 一般員工），點擊即填入帳密並自動送出；送出期間停用全部按鈕
- [x] 10.3 建立 `frontend/src/pages/ChangePasswordPage.jsx`：舊密碼、新密碼、確認新密碼三欄；密碼規則提示文字與後端 zod schema 一致
- [x] 10.4 改密碼成功後呼叫 `refreshUser()` 更新 `is_first_login`，再導向儀表板
- [x] 10.5 建立 `frontend/src/components/AppShell.jsx`：側邊導覽 + 頂部列（顯示姓名、角色徽章、登出），導覽項目依角色過濾
- [x] 10.6 建立 `frontend/src/pages/DashboardPage.jsx` 佔位頁（實際內容由 `attendance-punch` 填入）
- [x] 10.7 確認全部樣式使用 `@theme` token，無硬編碼色碼

## 11. 測試：前端元件

- [x] 11.1 `LoginPage.test.jsx`：三顆按鈕分別正確填入對應帳密並觸發登入
- [x] 11.2 登入請求進行中再次點擊不重複送出
- [x] 11.3 `ColdStartBanner.test.jsx`：請求逾 3 秒 → 橫幅出現；請求完成 → 橫幅消失
- [x] 11.4 請求 3 秒內完成 → 橫幅從未出現
- [x] 11.5 兩個並行慢請求 → 僅顯示一個橫幅，且第一個完成時橫幅**不**消失，兩個都完成才消失
- [x] 11.6 `ProtectedRoute` 測試：未登入導向登入頁；`is_first_login` 為 `true` 時導向改密碼頁且無法繞道其他頁面

## 12. 測試：端到端（SPEC §9.2 驗收情境 1）

- [x] 12.1 建立 `e2e/auth.spec.js`：點擊「💻 一般員工」按鈕 → 自動登入 → 被導向 `/change-password`
- [x] 12.2 手動輸入 `/dashboard` 網址 → 仍被導回 `/change-password`
- [x] 12.3 完成密碼修改 → 進入儀表板
- [x] 12.4 登出 → 以新密碼手動登入成功，且**不再**被導向改密碼頁
- [x] 12.5 以舊密碼登入 → 顯示錯誤訊息且停留在登入頁

## 13. 驗收

- [x] 13.1 `npm run db:reset` 重置資料
- [x] 13.2 `npm run test:backend` → 全綠
- [x] 13.3 `npm run test:frontend` → 全綠
- [x] 13.4 `npm run test:e2e` → 全綠
- [x] 13.5 手動確認：`npm run dev` 後點三顆按鈕皆能登入，且角色徽章與導覽項目正確
- [ ] 13.6 以 git 提交本 change 的所有變更
