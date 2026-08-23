## Why

場地預約（`SPEC.md` §4.4）是本專案唯一具備**並行正確性**要求的模組：兩個人同時搶同一個時段，系統必須恰好只讓一個人成功。這是最能展現後端功力的部分，也是最容易做錯的部分。

`SPEC.md` v1.1 已指出原始的 SELECT 預檢是 check-then-act (TOCTOU) 競態 —— 兩個並行請求可以同時查到「無衝突」然後都成功寫入。因此本 change 採雙層防護：應用層預檢負責回覆友善訊息（含衝突時段與預約人），資料庫排除約束（已於 `bootstrap-foundation` 建立）負責正確性保證。

視覺化的時間軸（§4.4）則是這個作品集在畫面上最有辨識度的一頁。

## What Changes

* 後端新增 `GET /api/rooms`：四個場地清單。
* 後端新增 `GET /api/room-bookings`：依場地與日期查詢預約，供時間軸渲染。
* 後端新增 `POST /api/room-bookings`：建立預約，含應用層重疊預檢與資料庫排除約束的錯誤轉譯，衝突時回 409 並附衝突時段與預約人姓名。
* 後端新增 `PATCH /api/room-bookings/:id/cancel`：取消預約（本人或 `admin`）。
* 後端新增 `DELETE /api/room-bookings/:id`：`admin` 強制釋放時段。
* 前端新增場地預約頁：日期選擇器 + 四場地的時間軸／甘特圖，以顏色方塊標示已佔用時段；預約表單與衝突提示。

## Capabilities

### New Capabilities

- `room-directory`: 場地清單查詢。
- `room-booking`: 預約建立、時段衝突阻擋（雙層防護）、取消、管理者強制釋放、時間軸查詢。
- `booking-timeline`: 前端時間軸視覺化與預約互動。

### Modified Capabilities

（無。排除約束已於 `bootstrap-foundation` 建立，本 change 僅使用它。）

## Impact

**新增檔案（後端）**

```
backend/src/routes/room.routes.js              backend/src/routes/roomBooking.routes.js
backend/src/controllers/room.controller.js     backend/src/controllers/roomBooking.controller.js
backend/src/services/roomBooking.service.js
backend/src/repositories/room.repository.js    backend/src/repositories/roomBooking.repository.js
backend/src/validators/roomBooking.schema.js
backend/tests/roomBooking.overlap.test.js      backend/tests/roomBooking.concurrent.test.js
backend/tests/roomBooking.permission.test.js   backend/tests/room.test.js
```

**新增檔案（前端）**

```
frontend/src/api/rooms.api.js
frontend/src/components/BookingTimeline.jsx    frontend/src/components/BookingBlock.jsx
frontend/src/components/BookingFormDialog.jsx  frontend/src/hooks/useRoomBookings.js
frontend/src/pages/VenueBookingPage.jsx
frontend/src/components/BookingTimeline.test.jsx
e2e/venueBooking.spec.js
```

**修改檔案**：`backend/src/app.js`、`frontend/src/routes.jsx`、`frontend/src/components/AppShell.jsx`。

**依賴既有實作**：`bootstrap-foundation` 的 `no_double_booking` 排除約束與 errorHandler 的 `23P01` → 409 轉譯；`auth-and-rbac` 的授權原語。
