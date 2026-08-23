## Why

打卡是本系統最核心、使用頻率最高的功能（`SPEC.md` §4.1）。它同時是後續 `requests-workflow` 中補打卡覆蓋邏輯的作用對象 —— 補打卡核准時要 UPSERT 的正是 `attendances` 這張表，因此打卡本身的資料寫入語意必須先定義清楚，否則補打卡無從覆蓋起。

這個模組有兩個容易寫錯且不易察覺的地方：

1. **遲到判定的邊界**。`SPEC.md` v1.1 §4.1 已明確定義為 `punch_in_time <= deadline` 為 `normal`、`> deadline` 為 `late`。這種邊界最常被寫成 `>=` 而錯，且錯了只影響「剛好卡在寬限期最後一秒」的少數紀錄，靠手動測試幾乎測不出來。
2. **營業日的推導**。`punch_date` 必須用台北時區推導（`SPEC.md` §5.1）。用 UTC 日期會讓早上 8 點的打卡記到前一天，且錯誤會沿著 `UNIQUE(user_id, punch_date)` 傳染到補打卡。

同時實作管理者的考勤時間設定（`SPEC.md` §3 系統管理列、§4.1），因為遲到判定的參數來自這裡。

## What Changes

* 後端新增打卡端點：`POST /api/attendance/punch-in`、`POST /api/attendance/punch-out`。
* 後端新增出勤查詢端點：`GET /api/attendance/me`（本人，支援分頁與日期區間）、`GET /api/attendance/today`（本人今日狀態）、`GET /api/attendance`（僅 `admin`，全公司）。
* 後端新增系統設定端點：`GET /api/settings`（已登入者皆可讀，前端需知道表定時間）、`PUT /api/settings`（僅 `admin`）。
* 遲到判定與工時計算服務，時間基準一律經 `utils/datetime.js` 的台北時區工具。
* 前端儀表板打卡面板：今日狀態卡、上下班打卡按鈕、即時狀態反映。
* 前端個人出勤紀錄表；管理者的全公司出勤檢視與考勤設定頁。

## Capabilities

### New Capabilities

- `attendance-punch`: 上下班打卡、遲到判定、工時計算、出勤紀錄查詢與防重複打卡。
- `system-settings`: 表定上下班時間與遲到寬限期的讀取與管理者維護。

### Modified Capabilities

（無。）

## Impact

**新增檔案（後端）**

```
backend/src/routes/attendance.routes.js        backend/src/routes/settings.routes.js
backend/src/controllers/attendance.controller.js
backend/src/controllers/settings.controller.js
backend/src/services/attendance.service.js     backend/src/services/settings.service.js
backend/src/repositories/attendance.repository.js
backend/src/repositories/settings.repository.js
backend/src/validators/attendance.schema.js    backend/src/validators/settings.schema.js
backend/tests/attendance.punchIn.test.js       backend/tests/attendance.punchOut.test.js
backend/tests/attendance.lateBoundary.test.js  backend/tests/attendance.query.test.js
backend/tests/settings.test.js
```

**新增檔案（前端）**

```
frontend/src/api/attendance.api.js             frontend/src/api/settings.api.js
frontend/src/components/PunchPanel.jsx         frontend/src/components/TodayStatusCard.jsx
frontend/src/components/AttendanceTable.jsx    frontend/src/hooks/useAttendance.js
frontend/src/pages/AttendancePage.jsx          frontend/src/pages/admin/SettingsPage.jsx
frontend/src/pages/admin/CompanyAttendancePage.jsx
frontend/src/components/PunchPanel.test.jsx
```

**修改檔案**：`backend/src/app.js`（掛載路由）、`frontend/src/pages/DashboardPage.jsx`（填入打卡面板）、`frontend/src/routes.jsx`、`frontend/src/components/AppShell.jsx`（新增導覽項目）。

**後續影響**：`requests-workflow` 的補打卡核准將對 `attendances` 執行 UPSERT，並複用本 change 的遲到判定與工時計算服務。
