## 1. 後端：請假時數計算（純函式）

- [x] 1.1 建立 `backend/src/services/leaveHours.service.js` 的 `calculateLeaveHours(startTime, endTime, settings, timezone)`
- [x] 1.2 演算法：將區間依台北時區逐日切分 → 跳過週六與週日 → 每個工作日計算 `[max(請假開始, 表定上班), min(請假結束, 表定下班)]` 的長度，負值取 0 → 加總
- [x] 1.3 為**純函式**（不讀資料庫、不讀全域時間），設定由參數傳入
- [x] 1.4 建立 `calculateOvertimeHours(startTime, endTime)`：單純回傳區間長度，**不扣除週末**（與請假規則刻意不同，不共用）

## 2. 後端：申請單資料存取與驗證

- [x] 2.1 建立 `backend/src/repositories/request.repository.js`：以資料表名為參數的通用 `create()`、`findByUser()`、`findById()`、`findPending()`、`updateReview()`
- [x] 2.2 `findPending()` 支援部門範圍篩選，並固定加上 `AND user_id <> $currentUserId`（排除自己送出的申請）
- [x] 2.3 `findByUser()` 與 `findPending()` 皆 JOIN `users` 與 `departments` 取得申請人姓名與部門名稱、審核者姓名
- [x] 2.4 建立 `backend/src/validators/request.schema.js`：三種申請單的 zod schema
- [x] 2.5 補打卡 schema 條件驗證：`type='in'` 需 `requested_in_time`、`type='out'` 需 `requested_out_time`、`type='both'` 兩者皆需且 out 晚於 in；`target_date` 不得為未來（台北時區）
- [x] 2.6 請假 schema：`leave_type` 限事假／病假／特別休假／公假，`end_time` 須晚於 `start_time`
- [x] 2.7 三種 schema 皆要求 `reason` 非空

## 3. 後端：申請單建立

- [x] 3.1 建立三個 service 的 `create()`，申請人一律取自 `req.user.id`，**明確忽略**請求主體中的 `user_id`
- [x] 3.2 請假建立時呼叫 `calculateLeaveHours()` 寫入 `hours`；時數為 0（區間全落在週末）時拋 400
- [x] 3.3 加班建立時呼叫 `calculateOvertimeHours()` 寫入 `hours`
- [x] 3.4 建立三組 controller 與 routes：`POST /api/punch-requests`、`/api/leave-requests`、`/api/overtime-requests`
- [x] 3.5 建立三組 `GET .../me`：支援 `status` 篩選，忽略查詢參數中的 `user_id`，依建立時間由新到舊排序
- [x] 3.6 於 `backend/src/app.js` 掛載三組路由

## 4. 後端：共用審核狀態機

- [x] 4.1 建立 `backend/src/services/requestReview.service.js` 的 `reviewRequest({ table, id, action, reviewNote, reviewer, onApprove })`
- [x] 4.2 流程：查申請單（不存在拋 404）→ 檢查 `status` 為 `pending`（否則拋 409）→ 檢查非自審（否則拋 403）→ 檢查部門範圍（manager 限同部門，否則拋 403）→ 更新申請單 → 若為核准則執行 `onApprove` 回呼
- [x] 4.3 `action` 僅接受 `approve` 或 `reject`，其他拋 400；`reject` 時 `review_note` 必填，缺少拋 400
- [x] 4.4 **整段流程包在 `withTransaction()` 內**，且交易內所有查詢皆使用同一個 `client`（禁止混用 pool 的 `query()`）
- [x] 4.5 建立三組 `PATCH .../:id/review` 端點，中介層順序為 `authenticate` → `authorize('manager','admin')` → controller 內部再做部門與自審檢查
- [x] 4.6 建立三組 `GET .../pending`：套用 `authorize('manager','admin')`，manager 限所屬部門、admin 全公司，皆排除自己送出的申請；無資料時回 200 空陣列

## 5. 後端：補打卡核准的出勤覆蓋（本 change 核心）

- [x] 5.1 建立 `punchRequest.service.js` 的 `onApprove(client, request)` 回呼
- [x] 5.2 流程：以同一個 `client` 讀取 `(user_id, target_date)` 的既有出勤紀錄
- [x] 5.3 **在應用層合併**：新的 `punch_in_time` 為「申請指定值 ?? 既有值」，`punch_out_time` 同理
- [x] 5.4 以合併後的時間呼叫 `attendance-punch` 的 `judgeStatus()` 與 `calculateWorkHours()` 重算衍生欄位（**複用既有純函式，不另寫一份**）
- [x] 5.5 執行 UPSERT，`DO UPDATE` 中兩個時間欄位使用 `COALESCE(EXCLUDED.x, attendances.x)`，而 `status` 與 `work_hours` **無條件採用重算結果**（不加 `COALESCE`）
- [x] 5.6 `punch_date` 直接採用申請單的 `target_date`，不重新推導，避免時區位移
- [x] 5.7 確認 UPSERT 使用的是 `attendance.repository.upsertAttendance()` 的同一入口並支援傳入 client

## 6. 測試：請假時數計算

- [x] 6.1 `backend/tests/leaveRequest.hours.test.js`：以表格驅動測試涵蓋純函式邊界
- [x] 6.2 單一工作日 `09:00`–`18:00`（表定同）→ `9`
- [x] 6.3 單一工作日 `13:00`–`17:00` → `4`
- [x] 6.4 **週五 `09:00` 至下週一 `18:00` → `18`**（排除週六日）
- [x] 6.5 工作日 `07:00`–`20:00`（表定 `09:00`–`18:00`）→ `9`（僅計交集）
- [x] 6.6 週六 `09:00` 至週日 `18:00` → `0`，經由 API 建立時回 **400**
- [x] 6.7 `end_time` 早於或等於 `start_time` → 400
- [x] 6.8 不合法假別 → 400
- [x] 6.9 加班：週六 `09:00`–`13:00` → `hours` 為 `4`（**不扣週末**）

## 7. 測試：補打卡覆蓋（SPEC §4.2 重點防線）

- [x] 7.1 `backend/tests/punchRequest.upsert.test.js`：**目標日期已有出勤紀錄** → 核准回 **200**（斷言不是 500），既有紀錄被更新
- [x] 7.2 **目標日期無出勤紀錄** → 核准回 200，新增一筆紀錄
- [x] 7.3 核准後查詢該 `(user_id, punch_date)` → 恰為一筆
- [x] 7.4 **`type='in'` 且該日已有 `punch_out_time`** → 核准後 `punch_out_time` **仍然保留**（驗證 `COALESCE`，這是最關鍵的一項）
- [x] 7.5 `type='out'` 且該日已有 `punch_in_time` → 核准後 `punch_in_time` 仍然保留
- [x] 7.6 `type='both'` → 兩個時間皆被覆蓋
- [x] 7.7 駁回補打卡 → 出勤紀錄完全未變更
- [x] 7.8 原狀態 `late`，補入寬限期內時間並核准 → `status` 變 `normal`
- [x] 7.9 原狀態 `normal`，補入超過寬限期時間並核准 → `status` 變 `late`
- [x] 7.10 補打卡指定的時間與某次正常打卡相同 → 兩者 `status` 完全相同（驗證共用判定函式）
- [x] 7.11 核准後同時具備上下班時間 → `work_hours` 重新計算正確
- [x] 7.12 核准後僅有單邊時間 → `work_hours` 為 `NULL`
- [x] 7.13 核准後出勤紀錄的 `punch_date` 等於申請單的 `target_date`（不因時區位移）
- [x] 7.14 交易回滾測試：以 mock 使出勤寫入失敗 → 申請單 `status` 仍為 `pending`

## 8. 測試：審核狀態機

- [x] 8.1 `backend/tests/requestReview.permission.test.js`：核准待審申請 → 200，`status` 為 `approved`，`reviewer_id` 與 `reviewed_at` 正確寫入
- [x] 8.2 駁回並填備註 → 200，`review_note` 被保存
- [x] 8.3 駁回未填備註 → 400
- [x] 8.4 對已核准的申請再次審核 → **409**，原結果未被覆蓋
- [x] 8.5 對已駁回的申請再次審核 → 409
- [x] 8.6 審核不存在的 id → 404
- [x] 8.7 `action` 非 `approve`/`reject` → 400
- [x] 8.8 以上情境對三種申請單各驗證一次（確認共用 service 對三者行為一致）

## 9. 測試：審核權限

- [x] 9.1 manager 審核同部門申請 → 200
- [x] 9.2 manager 審核跨部門申請 → **403**，狀態未變更
- [x] 9.3 admin 審核任意部門 → 200
- [x] 9.4 employee 呼叫審核端點 → 403
- [x] 9.5 manager 審核自己的申請 → **403**
- [x] 9.6 **admin 審核自己的申請 → 403**（禁止自審對所有角色一致）
- [x] 9.7 manager 的待審清單僅含所屬部門且**不含自己送出的申請**
- [x] 9.8 admin 的待審清單含全公司但不含自己送出的申請
- [x] 9.9 待審清單每筆含申請人姓名與部門名稱
- [x] 9.10 employee 呼叫待審清單 → 403
- [x] 9.11 無待審申請時 → 200 且為空陣列（非 404）

## 10. 測試：申請單建立

- [x] 10.1 `backend/tests/punchRequest.test.js`：`type='in'` 建立成功回 201，`status` 為 `pending`
- [x] 10.2 `type='in'` 未提供 `requested_in_time` → 400；`type='both'` 僅提供其一 → 400
- [x] 10.3 `target_date` 為未來 → 400
- [x] 10.4 `type='both'` 且 out 早於 in → 400
- [x] 10.5 缺少 `reason` → 400
- [x] 10.6 請求主體夾帶他人 `user_id` → 申請單仍屬 token 對應的使用者
- [x] 10.7 `GET .../me` 僅回傳本人申請，帶他人 `user_id` 參數無效
- [x] 10.8 `status` 篩選正確；已審核的申請回應含審核者姓名、`reviewed_at`、`review_note`

## 11. 前端：申請表單與清單

- [x] 11.1 建立 `frontend/src/api/requests.api.js`：三種申請單的建立、查詢、待審、審核
- [x] 11.2 建立 `RequestStatusBadge.jsx`：待審／已核准／已駁回三種狀態徽章（配色取自 `@theme` token）
- [x] 11.3 建立 `RequestTable.jsx`：通用申請清單表格，支援欄位設定，空資料顯示友善空狀態
- [x] 11.4 建立 `PunchRequestPage.jsx`：類型切換時動態顯示所需時間欄位並更新必填規則
- [x] 11.5 建立 `LeaveRequestPage.jsx`：選定起訖時間後**即時顯示預估時數**，計算規則與後端一致
- [x] 11.6 建立 `OvertimeRequestPage.jsx`
- [x] 11.7 三個表單皆在送出中停用送出按鈕，成功後顯示提示並導向「我的申請」，新申請出現在最上方
- [x] 11.8 建立 `MyRequestsPage.jsx`：三種申請的分頁籤清單，含狀態篩選與駁回備註顯示

## 12. 前端：審核中心

- [x] 12.1 建立 `ReviewCenterPage.jsx`：三個分頁籤，各自顯示待審數量
- [x] 12.2 建立 `ReviewDialog.jsx`：核准直接送出；駁回彈出對話框要求填寫原因，未填寫時送出按鈕停用
- [x] 12.3 審核成功後該筆自清單移除、待審數量減一，**不重新整理頁面**
- [x] 12.4 審核回應 409 時顯示繁體中文提示並重新載入待審清單
- [x] 12.5 以 `RoleGate` 限制審核中心僅 `manager` 與 `admin` 可見，`employee` 導覽列不顯示且直接輸入網址無內容
- [x] 12.6 更新 `frontend/src/routes.jsx` 與 `AppShell.jsx`

## 13. 測試：前端元件

- [x] 13.1 `ReviewDialog.test.jsx`：駁回時未填備註 → 送出按鈕停用；填寫後啟用
- [x] 13.2 核准後該筆自清單移除且待審數量減一
- [x] 13.3 審核回應 409 → 顯示提示並觸發清單重新載入
- [x] 13.4 請假表單：選定跨週末區間 → 預估時數與後端計算一致
- [x] 13.5 補打卡表單：類型切為 `both` → 出現 `requested_out_time` 欄位且為必填

## 14. 測試：端到端（SPEC §9.2 驗收情境 2）

- [x] 14.1 建立 `e2e/punchRequest.spec.js`：以 employee 登入 → 對「已有出勤紀錄的日期」送出補打卡申請
- [x] 14.2 切換為 manager 帳號 → 於審核中心看到該筆申請 → 核准
- [x] 14.3 切回 employee → 出勤紀錄頁顯示該日時間已更新、狀態已改變
- [x] 14.4 **全程無任何 500 回應**（於測試中攔截網路回應斷言）
- [x] 14.5 追加：manager 嘗試核准自己送出的申請 → 看到無權限提示

## 15. 驗收

- [x] 15.1 `npm run db:reset`
- [x] 15.2 `npm run test:backend` → 全綠（特別確認 7.4「`type='in'` 保留既有下班時間」通過）
- [x] 15.3 `npm run test:frontend` → 全綠
- [x] 15.4 `npm run test:e2e` → 全綠
- [x] 15.5 手動確認：對已有出勤紀錄的日期送補打卡並核准，出勤頁的時間與狀態正確更新且下班時間未消失
- [ ] 15.6 以 git 提交本 change 的所有變更
