## 1. 後端：場地清單

- [x] 1.1 建立 `backend/src/repositories/room.repository.js`：`findAll()` 依 `id` 排序（確保前端時間軸欄位順序穩定）
- [x] 1.2 建立 controller 與 `backend/src/routes/room.routes.js`：`GET /api/rooms`（需 `authenticate`）
- [x] 1.3 於 `backend/src/app.js` 掛載路由

## 2. 後端：預約資料存取

- [x] 2.1 建立 `backend/src/repositories/roomBooking.repository.js`
- [x] 2.2 `findConflicts(roomId, startTime, endTime, client)`：實作 `SPEC.md` §4.4 的預檢 SQL，JOIN `users` 取得預約人姓名，條件為 `status = 'confirmed' AND start_time < $end AND end_time > $start`
- [x] 2.3 `findByDate({ date, roomId, status })`：**預設僅回 `status = 'confirmed'`**，JOIN `rooms` 與 `users` 取得場地名稱與預約人姓名
- [x] 2.4 `create()`、`findById()`、`cancelById()`、`deleteById()`
- [x] 2.5 全部使用參數化查詢並明確列出欄位

## 3. 後端：預約建立與衝突處理

- [x] 3.1 建立 `backend/src/validators/roomBooking.schema.js`：`room_id`、`title`、`start_time`、`end_time` 必填；`end_time` 須晚於 `start_time`；**單筆預約不得跨日**（台北時區）
- [x] 3.2 建立 `backend/src/services/roomBooking.service.js` 的 `createBooking()`：驗證場地存在（不存在拋 404）
- [x] 3.3 執行 `findConflicts()` 預檢，命中則拋 409，錯誤內容包含**衝突時段與預約人姓名**（繁體中文訊息）
- [x] 3.4 執行 INSERT；若資料庫拋 `23P01`，交由 errorHandler 轉為 409（**確認不會外洩為 500**）
- [x] 3.5 預約人一律取自 `req.user.id`，**明確忽略**請求主體中的 `user_id`
- [x] 3.6 確認應用層預檢的判定式（`<` 與 `>`）與資料庫排除約束的半開區間 `'[)'` 行為完全一致

## 4. 後端：查詢、取消與強制釋放

- [x] 4.1 `GET /api/room-bookings`：支援 `date`、`room_id`、`status` 參數；查無資料回 200 空陣列
- [x] 4.2 `PATCH /api/room-bookings/:id/cancel`：預約人本人或 `admin` 可執行；他人執行回 403；不存在回 404；已為 `cancelled` 回 409
- [x] 4.3 取消為軟刪除（`status` 改為 `cancelled`），保留紀錄；因排除約束帶 `WHERE status = 'confirmed'`，取消後時段自動釋出
- [x] 4.4 `DELETE /api/room-bookings/:id`：套用 `authorize('admin')`，實際刪除該列；非 admin 回 403
- [x] 4.5 建立 controller 與 `backend/src/routes/roomBooking.routes.js` 並掛載

## 5. 測試：重疊拓撲（本 change 的重點防線）

- [x] 5.1 `backend/tests/roomBooking.overlap.test.js`：以既有預約 09:00–11:00 為基準，建立表格驅動測試
- [x] 5.2 完全相同 09:00–11:00 → **409**
- [x] 5.3 被包含 09:30–10:30 → **409**
- [x] 5.4 包含既有 08:00–12:00 → **409**
- [x] 5.5 前緣搭到 08:00–10:00 → **409**
- [x] 5.6 後緣搭到 10:00–12:00 → **409**
- [x] 5.7 **首尾相接 11:00–12:00 → 201**（必須放行）
- [x] 5.8 **緊接在前 08:00–09:00 → 201**
- [x] 5.9 不同場地同時段 → 201
- [x] 5.10 既有預約為 `cancelled` 時，同時段預約 → 201
- [x] 5.11 409 回應內容包含衝突的開始時間、結束時間與**預約人姓名**

## 6. 測試：並行正確性

- [x] 6.1 `backend/tests/roomBooking.concurrent.test.js`：以 `Promise.all` 同時送出兩筆同場地同時段的預約
- [x] 6.2 斷言**恰好一筆 201、一筆 409**
- [x] 6.3 斷言資料庫中該場地該時段的 `confirmed` 預約**恰為一筆**
- [x] 6.4 斷言兩個回應中**沒有任何 500**
- [x] 6.5 繞過應用層預檢直接觸發 `23P01`（例如以 mock 使 `findConflicts` 回空陣列），驗證仍回 **409 而非 500**

## 7. 測試：查詢與權限

- [x] 7.1 `backend/tests/roomBooking.permission.test.js`：預約成功回 201，`user_id` 為 token 對應使用者
- [x] 7.2 請求主體夾帶他人 `user_id` → 預約仍歸屬 token 使用者
- [x] 7.3 缺少必填欄位 → 400；`end_time` 早於 `start_time` → 400；跨日預約 → 400
- [x] 7.4 `room_id` 不存在 → 404
- [x] 7.5 `GET /api/room-bookings?date=` 回傳該日全部場地預約，含場地名稱與預約人姓名
- [x] 7.6 帶 `room_id` 篩選正確；**預設不含 `cancelled` 的預約**
- [x] 7.7 查無資料 → 200 空陣列
- [x] 7.8 預約人取消自己的預約 → 200，`status` 為 `cancelled`
- [x] 7.9 employee 取消他人預約 → 403，狀態未變更
- [x] 7.10 admin 取消他人預約 → 200
- [x] 7.11 admin `DELETE` → 200/204 且該列被移除；非 admin `DELETE` → 403
- [x] 7.12 取消後同時段可重新預約 → 201
- [x] 7.13 重複取消 → 409；取消不存在的 id → 404
- [x] 7.14 `backend/tests/room.test.js`：`GET /api/rooms` 回四個場地且欄位完整；未登入 → 401；多次呼叫順序一致

## 8. 前端：時間軸元件

- [x] 8.1 建立 `frontend/src/api/rooms.api.js`
- [x] 8.2 建立 `frontend/src/hooks/useRoomBookings.js`：依日期取得預約資料、提供建立與取消動作並更新本地狀態
- [x] 8.3 建立 `frontend/src/components/BookingBlock.jsx`：以 CSS 百分比定位的色塊，`left` 與 `width` 依時段對時間軸總範圍的比例計算
- [x] 8.4 色塊顯示預約標題與預約人姓名；**當前使用者自己的預約**以強調色邊框與他人區隔
- [x] 8.5 建立 `frontend/src/components/BookingTimeline.jsx`：四個場地並列、時間刻度涵蓋營業時段、色塊定位正確
- [x] 8.6 時間軸置於 `overflow-x: auto` 容器內，確保窄螢幕橫向捲動時**頁面本身不橫向捲動**
- [x] 8.7 當日無預約時仍完整呈現場地與刻度，並顯示友善空狀態

## 9. 前端：預約互動

- [x] 9.1 建立 `frontend/src/components/BookingFormDialog.jsx`：場地、標題、起訖時間欄位，驗證規則與後端一致
- [x] 9.2 點擊時間軸空白時段 → 開啟表單且**場地與起始時間依點擊位置預先填入**
- [x] 9.3 預約成功 → 時間軸**不重新整理頁面**即出現新色塊
- [x] 9.4 回應 409 → 顯示繁體中文衝突提示（含衝突時段與預約人姓名），並重新載入時間軸使畫面同步
- [x] 9.5 送出中停用送出按鈕防重複建立
- [x] 9.6 點擊自己的色塊 → 顯示取消選項；點擊他人色塊（非 admin）→ **不顯示**取消選項
- [x] 9.7 admin 點擊任何色塊 → 顯示強制釋放選項，執行後時段立即可重新預約
- [x] 9.8 建立 `frontend/src/pages/VenueBookingPage.jsx`：日期選擇器 + 時間軸 + 預約表單
- [x] 9.9 更新 `frontend/src/routes.jsx` 與 `AppShell.jsx` 導覽項目

## 10. 測試：前端元件

- [x] 10.1 `BookingTimeline.test.jsx`：四個場地全部渲染，順序穩定
- [x] 10.2 一筆 09:00–11:00 的預約（時間軸自 08:00 起算）→ 色塊的 `left` 與 `width` 百分比正確
- [x] 10.3 自己的預約色塊具備區隔樣式
- [x] 10.4 當日無預約 → 仍渲染場地與刻度並顯示空狀態
- [x] 10.5 預約回應 409 → 顯示含預約人姓名的衝突提示並觸發重新載入
- [x] 10.6 點擊他人色塊（非 admin）不顯示取消選項

## 11. 測試：端到端（SPEC §9.2 驗收情境 3）

- [x] 11.1 建立 `e2e/venueBooking.spec.js`：登入 → 於時間軸建立一筆 09:00–11:00 的預約 → 色塊出現
- [x] 11.2 再送出同場地 10:00–12:00 的預約 → 顯示 **409 衝突提示，且提示中包含衝突時段與預約人姓名**
- [x] 11.3 送出同場地 11:00–12:00 的預約 → **成功建立**（首尾相接放行）
- [x] 11.4 取消自己的預約 → 色塊消失，同時段可重新預約成功
- [x] 11.5 全程無任何 500 回應

## 12. 驗收

- [x] 12.1 `npm run db:reset`
- [x] 12.2 **在實際的 PostgreSQL 上確認 `btree_gist` 擴充與 `no_double_booking` 排除約束存在且生效**（若目標為 Neon，須在 Neon 上實測一次）
- [x] 12.3 `npm run test:backend` → 全綠（特別確認 5.7 首尾相接放行與 6.2 並行恰好一筆成功）
- [x] 12.4 `npm run test:frontend` → 全綠
- [x] 12.5 `npm run test:e2e` → 全綠
- [x] 12.6 手動確認：時間軸色塊位置與實際時段相符，衝突提示含預約人姓名
- [x] 12.7 以 git 提交本 change 的所有變更
