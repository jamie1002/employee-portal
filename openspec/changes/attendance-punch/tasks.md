## 1. 後端：系統設定

- [x] 1.1 建立 `backend/src/repositories/settings.repository.js`：`getSettings()`（讀取 `id = 1` 的單列）、`updateSettings()`
- [x] 1.2 建立 `backend/src/validators/settings.schema.js`：`work_start_time` / `work_end_time` 為 `HH:mm` 格式、`grace_period_minutes` 為 0~240 的整數、且 `work_end_time` 必須晚於 `work_start_time`
- [x] 1.3 建立 `backend/src/services/settings.service.js` 與 controller
- [x] 1.4 建立 `backend/src/routes/settings.routes.js`：`GET /api/settings`（需 `authenticate`）、`PUT /api/settings`（需 `authenticate` + `authorize('admin')`）

## 2. 後端：出勤核心邏輯（純函式）

- [x] 2.1 於 `backend/src/services/attendance.service.js` 建立 `judgeStatus(punchInTime, settings, timezone)`：回傳 `'normal'` 或 `'late'`，判定式為 `punchInTime <= workStart + grace` 即 `normal`
- [x] 2.2 建立 `calculateWorkHours(punchInTime, punchOutTime)`：回傳四捨五入至小數點後兩位的數值；任一時間為空則回傳 `null`
- [x] 2.3 兩個函式皆為**純函式**（不讀資料庫、不讀全域時間），使邊界測試可獨立執行，且供 `requests-workflow` 直接複用
- [x] 2.4 時間比較一律經 `utils/datetime.js` 轉為 `APP_TIMEZONE` 後進行，禁止使用伺服器本地時間

## 3. 後端：出勤資料存取

- [x] 3.1 建立 `backend/src/repositories/attendance.repository.js`：`findByUserAndDate()`、`findByUser()`（含日期區間與分頁）、`findAll()`（含使用者姓名與部門名稱 JOIN）、`countByUser()`
- [x] 3.2 建立 `upsertAttendance()`：單一入口負責寫入出勤紀錄並**一併計算 `work_hours`**，`requests-workflow` 的補打卡核准將複用此函式
- [x] 3.3 所有查詢使用參數化查詢並明確列出欄位

## 4. 後端：打卡端點

- [x] 4.1 `punchIn()` service：以 `getBusinessDate()` 取得台北時區當日 → 查詢當日紀錄 → 已有 `punch_in_time` 則拋 409 → 讀取設定判定狀態 → 寫入紀錄
- [x] 4.2 `punchOut()` service：查詢當日紀錄 → 無紀錄或 `punch_in_time` 為空則拋 400 → 已有 `punch_out_time` 則拋 409 → 更新時間並計算工時
- [x] 4.3 兩個 service 的打卡對象一律取自 `req.user.id`，**明確忽略**請求主體中的任何 `user_id`
- [x] 4.4 建立 `GET /api/attendance/today`：當日無紀錄時回 **200** 且各欄位為 `null`，另附 `has_punched_in`、`has_punched_out` 布林欄位
- [x] 4.5 建立 `GET /api/attendance/me`：支援 `start_date`、`end_date`、`page`、`page_size`，回應含總筆數；忽略查詢參數中的 `user_id`
- [x] 4.6 建立 `GET /api/attendance`：套用 `authorize('admin')`，支援 `user_id` 與 `department_id` 篩選
- [x] 4.7 建立 routes 與 controller，並於 `backend/src/app.js` 掛載

## 5. 測試：遲到判定邊界（本 change 的重點防線）

- [x] 5.1 `backend/tests/attendance.lateBoundary.test.js`：09:00 + 寬限 10 分，`08:30:00` → `normal`
- [x] 5.2 `09:05:00` → `normal`
- [x] 5.3 **`09:10:00` → `normal`**（恰好等於截止時刻）
- [x] 5.4 **`09:10:01` → `late`**（超過一秒）—— 5.3 與 5.4 必須成對存在，否則無法區分 `<` 與 `<=`
- [x] 5.5 寬限設為 `0` 時，`09:00:00` → `normal`、`09:00:01` → `late`
- [x] 5.6 管理者將寬限由 10 改為 0 後打卡 → 判定使用新設定（不使用快取）

## 6. 測試：營業日時區

- [x] 6.1 以假時鐘將 UTC 設為某日 `23:30` 後打卡 → `punch_date` 為台北時區的**隔日**
- [x] 6.2 以假時鐘將 UTC 設為某日 `15:30` 後打卡 → `punch_date` 為台北時區的同日
- [x] 6.3 確認 `punch_date` 的值與 `(now() AT TIME ZONE 'Asia/Taipei')::date` 一致

## 7. 測試：打卡防呆

- [x] 7.1 `backend/tests/attendance.punchIn.test.js`：首次上班打卡回 201 並建立紀錄
- [x] 7.2 重複上班打卡回 **409**（非 500），且原 `punch_in_time` 未被覆蓋
- [x] 7.3 未帶 token 打卡回 401
- [x] 7.4 請求主體夾帶他人 `user_id` → 紀錄仍寫在 token 對應的使用者身上
- [x] 7.5 `backend/tests/attendance.punchOut.test.js`：正常下班打卡回 200 並寫入 `work_hours`
- [x] 7.6 尚未上班即下班 → 400
- [x] 7.7 重複下班打卡 → 409
- [x] 7.8 上班 `09:00:00`、下班 `18:30:00` → `work_hours` 為 `9.50`
- [x] 7.9 並行送出兩次上班打卡（`Promise.all`）→ 恰好一筆成功、一筆 409（驗證唯一約束為第二道防線）

## 8. 測試：查詢與權限

- [x] 8.1 `backend/tests/attendance.query.test.js`：`GET /api/attendance/me` 僅回傳本人紀錄，依日期由新到舊排序
- [x] 8.2 日期區間與分頁參數正確生效，回應含總筆數
- [x] 8.3 查詢參數帶他人 `user_id` → 仍僅回傳本人紀錄
- [x] 8.4 `GET /api/attendance/today` 當日無紀錄 → 回 **200** 且 `has_punched_in` 為 `false`
- [x] 8.5 `admin` 呼叫 `GET /api/attendance` → 200 且含姓名與部門名稱
- [x] 8.6 `employee` 與 `manager` 呼叫 `GET /api/attendance` → 403

## 9. 測試：系統設定

- [x] 9.1 `backend/tests/settings.test.js`：已登入者 `GET /api/settings` → 200 且為單一物件
- [x] 9.2 未登入 → 401
- [x] 9.3 `admin` `PUT /api/settings` → 200
- [x] 9.4 `manager` 與 `employee` `PUT` → 403 且設定未變更
- [x] 9.5 下班時間早於或等於上班時間 → 400
- [x] 9.6 `grace_period_minutes` 為 `-1` 或 `241` → 400
- [x] 9.7 時間格式非 `HH:mm` → 400
- [x] 9.8 資料庫中 `system_settings` 列數恆為 1（嘗試插入第二列應被 CHECK 約束拒絕）

## 10. 前端：打卡面板

- [x] 10.1 建立 `frontend/src/api/attendance.api.js` 與 `settings.api.js`
- [x] 10.2 建立 `frontend/src/hooks/useAttendance.js`：封裝今日狀態取得、打卡動作與狀態更新
- [x] 10.3 建立 `frontend/src/components/TodayStatusCard.jsx`：顯示今日打卡時間、狀態徽章（正常／遲到，以 Neon Cyan 與警示色區分）、當前工時
- [x] 10.4 建立 `frontend/src/components/PunchPanel.jsx`：上下班打卡按鈕，依今日狀態決定啟用／停用；送出中停用按鈕防重複點擊
- [x] 10.5 打卡成功後**不重新整理頁面**即更新狀態卡；失敗（409）時顯示繁體中文提示並重新取得今日狀態使畫面與後端一致
- [x] 10.6 將打卡面板填入 `frontend/src/pages/DashboardPage.jsx`

## 11. 前端：出勤紀錄與管理頁

- [x] 11.1 建立 `frontend/src/components/AttendanceTable.jsx`：日期、上下班時間、狀態徽章、工時；空資料時顯示友善的空狀態而非空白表格
- [x] 11.2 建立 `frontend/src/pages/AttendancePage.jsx`：個人出勤紀錄，含日期區間篩選與分頁
- [x] 11.3 建立 `frontend/src/pages/admin/CompanyAttendancePage.jsx`：全公司出勤，含使用者與部門篩選（以 `RoleGate` 限 `admin`）
- [x] 11.4 建立 `frontend/src/pages/admin/SettingsPage.jsx`：考勤設定表單，驗證規則與後端 zod schema 一致，並以文字說明「修改僅影響後續打卡，不回溯重算歷史紀錄」
- [x] 11.5 更新 `frontend/src/routes.jsx` 與 `AppShell.jsx` 導覽項目（依角色顯示）

## 12. 測試：前端元件

- [x] 12.1 `PunchPanel.test.jsx`：尚未打卡時「上班打卡」啟用、「下班打卡」停用
- [x] 12.2 已上班未下班時按鈕狀態互換，且顯示打卡時間與狀態徽章
- [x] 12.3 打卡成功後狀態卡即時更新，未觸發頁面重新載入
- [x] 12.4 打卡回應 409 時顯示錯誤提示並重新取得今日狀態
- [x] 12.5 送出中再次點擊不重複送出

## 13. 驗收

- [x] 13.1 `npm run db:reset`
- [x] 13.2 `npm run test:backend` → 全綠（特別確認 5.3 與 5.4 兩項邊界測試皆存在且通過）
- [x] 13.3 `npm run test:frontend` → 全綠
- [x] 13.4 `npm run test:e2e` → 全綠（既有的認證 E2E 不得因本 change 而失敗）
- [x] 13.5 手動確認：以 employee 登入 → 打上班卡 → 狀態卡即時更新 → 再點一次顯示 409 提示 → 打下班卡 → 工時正確
- [x] 13.6 手動確認：以 admin 修改寬限期為 0 後，新的打卡判定立即改變
- [x] 13.7 以 git 提交本 change 的所有變更
