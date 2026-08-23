## 1. 後端：容錯 mailer

- [x] 1.1 建立 `backend/src/services/mailer.service.js` 的 `sendMail({ to, subject, text, html })`
- [x] 1.2 `SMTP_HOST` / `SMTP_USER` / `SMTP_PASS` 任一未設定時走**模擬分支**：以繁體中文於日誌輸出收件者、主旨與內文摘要，回傳 `{ ok: true, simulated: true }`
- [x] 1.3 SMTP 已設定時以 `nodemailer` 發送；**整段以 try/catch 包住**，失敗僅記錄錯誤並回傳 `{ ok: false, error }`
- [x] 1.4 建立 `buildAccountCreatedMail()`：繁體中文內容，含姓名、登入電子郵件、系統網址與「首次登入需修改密碼」提示；**不得包含明文密碼**
- [x] 1.5 確認呼叫端**不以 mailer 回傳值決定 API 成敗**

## 2. 後端：員工與部門管理

- [x] 2.1 建立 `backend/src/repositories/department.repository.js`：`findAll()`（JOIN 取主管姓名與成員人數）、`create()`、`update()`、`deleteById()`
- [x] 2.2 擴充 `user.repository.js`：`findAll({ departmentId })`、`create()`、`update()`、`deleteById()`；一律明確列出欄位，**永不回傳 `password_hash`**
- [x] 2.3 建立 `backend/src/validators/user.schema.js`：姓名、電子郵件格式、角色列舉、部門存在性、初始密碼強度
- [x] 2.4 建立 `backend/src/services/user.service.js` 的 `createUser()`：先寫入資料庫並提交 → **再**呼叫 `sendMail()`（順序不可顛倒）
- [x] 2.5 電子郵件重複時捕捉 `23505` 並回 409（訊息為繁體中文）
- [x] 2.6 `deleteUser()`：目標為自己時拋 400
- [x] 2.7 `listUsers()`：**在服務層依角色決定範圍** —— `manager` 一律限縮為自身 `department_id`，忽略請求帶來的任何部門參數；`employee` 拋 403
- [x] 2.8 部門服務：指定部門主管時驗證該使用者角色為 `manager` 或 `admin`，否則拋 400
- [x] 2.9 建立三組 routes 與 controller（`/api/users`、`/api/departments`）並掛載

## 3. 後端：展示資料重置

- [x] 3.1 建立業務資料表清單常數（供 seed 與 reset 共用），確保新增資料表時只需維護一處
- [x] 3.2 建立 `backend/src/services/demo.service.js` 的 `resetDemoData()`：**於 `withTransaction()` 內**執行 `TRUNCATE ... RESTART IDENTITY CASCADE` 後重跑 seed
- [x] 3.3 回傳各資料表筆數摘要
- [x] 3.4 建立 `POST /api/demo/reset`：中介層 `authenticate` → `authorize('admin')`
- [x] 3.5 確認重置後三組展示帳號的 `is_first_login` 回復為 `true`、密碼回復為預設值

## 4. 測試：mailer 容錯（SPEC §6.4）

- [x] 4.1 `backend/tests/mailer.test.js`：SMTP 未設定時建立帳號 → 回 **201**，帳號確實寫入資料庫
- [x] 4.2 SMTP 未設定時 mailer 回傳 `simulated: true` 且日誌輸出含收件者與主旨
- [x] 4.3 以 mock 使 SMTP 發送拋出例外 → 建立帳號仍回 **201**
- [x] 4.4 發信失敗的錯誤**不出現在 API 回應**中
- [x] 4.5 通知信內容**不含明文密碼**
- [x] 4.6 帳號建立失敗（電子郵件重複）時**不發送任何信**

## 5. 測試：員工與部門管理

- [x] 5.1 `backend/tests/user.management.test.js`：admin 建立帳號 → 201，`is_first_login` 為 `true`，回應**不含** `password_hash`
- [x] 5.2 新帳號以初始密碼登入成功且 `is_first_login` 為 `true`
- [x] 5.3 電子郵件重複 → 409；角色不合法 → 400；部門不存在 → 400
- [x] 5.4 manager 與 employee 建立帳號 → 403
- [x] 5.5 admin 修改成功 → 200；修改為已存在的電子郵件 → 409
- [x] 5.6 admin 刪除帳號 → 200/204 且無法再登入；刪除自己 → **400**；刪除不存在 → 404
- [x] 5.7 admin `GET /api/users` → 全公司且不含 `password_hash`
- [x] 5.8 **manager `GET /api/users` → 僅所屬部門成員**
- [x] 5.9 **manager 帶其他部門 `department_id` 查詢 → 仍僅得所屬部門成員（或 403）**
- [x] 5.10 employee `GET /api/users` → 403
- [x] 5.11 部門清單含主管姓名與成員人數；指定 employee 為部門主管 → 400
- [x] 5.12 刪除仍有成員的部門 → 200 且成員保留、`department_id` 為 `NULL`
- [x] 5.13 非 admin 維護部門 → 403

## 6. 測試：展示資料重置（SPEC §7.3）

- [x] 6.1 `backend/tests/demo.reset.test.js`：admin 重置 → 200 且回傳筆數摘要
- [x] 6.2 manager 與 employee 重置 → 403 且資料未變更；未登入 → 401
- [x] 6.3 重置前建立額外申請單與預約 → 重置後這些資料消失
- [x] 6.4 **重置後三組展示帳號的 `is_first_login` 皆為 `true`**，且可用預設密碼登入
- [x] 6.5 各表筆數符合種子定義（`rooms` 為 4、`system_settings` 為 1，其餘與 seed 一致）—— 此斷言同時可揪出 TRUNCATE 表清單的遺漏
- [x] 6.6 重置後建立新資料，其 id 自 1 起算
- [x] 6.7 連續重置兩次皆成功且結果相同
- [x] 6.8 以 mock 使 seed 步驟失敗 → 全部回滾，資料維持重置前狀態

## 7. 前端：管理頁面

- [x] 7.1 建立 `frontend/src/api/users.api.js` 與 `demo.api.js`
- [x] 7.2 建立 `frontend/src/pages/admin/UserManagementPage.jsx`：員工清單、建立／修改／刪除，操作後清單即時更新
- [x] 7.3 建立 `frontend/src/pages/admin/DepartmentPage.jsx`：部門清單與維護
- [x] 7.4 建立 `frontend/src/pages/manager/TeamPage.jsx`：**唯讀**的部門成員檢視，不顯示任何建立、修改、刪除操作
- [x] 7.5 以 `RoleGate` 限制存取，`employee` 導覽列不顯示且直接輸入網址無內容
- [x] 7.6 建立 `frontend/src/components/DemoResetButton.jsx`：二次確認對話框 → 執行中停用並顯示進度 → 成功後顯示筆數摘要並**強制登出導向登入頁**
- [x] 7.7 重置按鈕僅 `admin` 可見
- [x] 7.8 更新 `frontend/src/routes.jsx` 與 `AppShell.jsx`

## 8. 測試：前端元件

- [x] 8.1 `DemoResetButton.test.jsx`：點擊後彈出確認對話框，未確認不送出請求
- [x] 8.2 執行中按鈕停用，不可重複觸發
- [x] 8.3 重置成功後觸發登出並導向登入頁
- [x] 8.4 manager 頁面為唯讀，不渲染建立／修改／刪除按鈕

## 9. 部署設定

- [x] 9.1 完整化 `.env.example`：涵蓋前後端全部變數，每項附繁體中文說明與範例值，**不含任何真實密鑰或連線字串**
- [x] 9.2 於 `backend/src/config/env.js` 加入檢查：`NODE_ENV === 'production'` 且 `CORS_ORIGINS` 未設定或為 `*` 時，**啟動即以繁體中文訊息終止**
- [x] 9.3 建立 `render.yaml`：後端服務的建置與啟動指令、`healthCheckPath: /api/health`、所需環境變數清單（值留空）
- [x] 9.4 建立 `vercel.json`：建置輸出目錄與 SPA 路由改寫規則（直接輸入子路徑不得 404）
- [x] 9.5 建立 `db/migrations/README.md`：對 Neon.tech 執行 migration 與 seed 的步驟、連線字串格式、SSL 注意事項
- [ ] 9.6 實測 SSL 自動偵測：以 Neon 連線字串執行 migration 確認可連線（此步驟同時驗證 `btree_gist` 在 Neon 可用）—— 需使用者提供實際 Neon 連線字串才能執行，非自動化流程可代勞，待使用者手動驗證

## 10. 持續整合

- [x] 10.1 建立 `.github/workflows/ci.yml`：push 與 pull request 觸發
- [x] 10.2 以 `services: postgres:16` 提供資料庫，設定健康檢查等待就緒
- [x] 10.3 步驟依序為：安裝相依 → `npm run db:migrate` → `npm run db:seed` → `npm run test:backend` → `npm run test:frontend` → 前端 build → `npm run test:e2e`
- [x] 10.4 **確認 CI 使用的是與本機相同的 `db:migrate` / `db:seed` 指令與同一套測試 helper**，不另寫第二份初始化流程
- [x] 10.5 Playwright 失敗時以 `actions/upload-artifact` 上傳截圖與 trace
- [x] 10.6 CI 設定檔中不含真實密鑰，`JWT_SECRET` 等使用明顯的測試假值
- [x] 10.7 安裝 Playwright 瀏覽器時使用快取以縮短執行時間

## 11. 專案文件

- [x] 11.1 撰寫 `README.md` 的專案簡介、功能總覽與畫面截圖位置
- [x] 11.2 架構說明：monorepo 結構、前後端技術棧、資料庫、部署拓撲（Vercel + Render + Neon）
- [x] 11.3 本機啟動步驟：從零到登入成功的完整指令序列，可被他人依樣執行
- [x] 11.4 技術決策章節：**Bearer Token 而非 HTTP-only Cookie 的理由與取捨**、**`bcryptjs` 而非 `bcrypt` 的理由**、**場地預約採用資料庫排除約束的理由**（含 TOCTOU 說明）、時區處理策略
- [x] 11.5 已知範圍限制章節：假別配額管理、主管優先預約權限、跨日班別、申請單撤回、缺勤自動標記、加班報表檔案匯出 —— 各附一句未實作的原因
- [x] 11.6 展示帳號清單與一鍵代入按鈕說明
- [x] 11.7 測試說明：三層測試的執行指令與涵蓋範圍

## 12. 驗收

- [x] 12.1 `npm run db:reset`
- [x] 12.2 `npm run test:backend` → 全綠（214/214）
- [x] 12.3 `npm run test:frontend` → 全綠（33/33）
- [x] 12.4 `npm run test:e2e` → 全綠（9/9，**SPEC §9.2 三大驗收情境全數通過**）
- [x] 12.5 手動確認：未設定 SMTP 的環境下建立帳號成功，日誌出現模擬發信訊息（以 curl 實測確認）
- [x] 12.6 手動確認：admin 觸發重置 → 成功 → 展示帳號 `is_first_login` 回復為 `true`（以 curl 實測確認端點行為；前端二次確認與強制登出已由 `DemoResetButton.test.jsx` 覆蓋）
- [x] 12.7 手動對照 `SPEC.md` §3 RBAC 矩陣逐格確認，每一格都有對應實作與測試
- [x] 12.8 手動對照 `SPEC.md` §6 避坑清單六點與 §7 作品集三功能，全部落實
- [ ] 12.9 CI 於 GitHub 上實際執行一次並通過 —— 需先 push 至 GitHub 遠端，待使用者確認後執行
- [x] 12.10 以 git 提交本 change 的所有變更（commit `af33b01`）
