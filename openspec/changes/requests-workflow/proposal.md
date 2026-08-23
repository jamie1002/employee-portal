## Why

補打卡、請假、加班三種申請單在資料模型與審核流程上高度同構（`SPEC.md` §4.2、§4.3）：都是「員工提出 → 主管或管理者核准／駁回 → 狀態變更」。把三者放在同一個 change 可以共用一套審核狀態機與權限規則，避免寫成三份會逐漸分歧的邏輯。

本 change 承載 `SPEC.md` 明確點名的關鍵風險：

* **§4.2 補打卡覆蓋**：核准後必須 UPSERT 出勤紀錄，不得因唯一約束產生 500。v1.1 進一步指出，UPSERT 若不使用 `COALESCE`，`type = 'in'` 的補單會把該日原有的 `punch_out_time` 清成 `NULL` —— API 回 200 但資料悄悄壞掉，比 500 更難察覺。
* **§4.3 請假時數**：必須逐日切分並排除週末，不能用近似算法。
* **§3.1 審核權限**：主管僅能審核同部門，且任何人（含 admin）不得審核自己的申請。

## What Changes

* 後端新增三組同構的申請單端點（補打卡／請假／加班），各含建立、查詢本人、查詢待審清單、審核。
* 建立共用的審核狀態機：僅允許 `pending → approved | rejected`，重複審核回 409。
* 審核權限組合 `authenticate` + `authorize('manager', 'admin')` + `assertSameDepartment` + `assertNotSelfReview`。
* 補打卡核准時於**單一交易**內更新申請單並對 `attendances` 執行帶 `COALESCE` 的 UPSERT，並以 `attendance-punch` 的純函式重新判定狀態與工時。
* 請假時數計算：逐工作日切分，僅計入表定工時區間與請假區間的交集。
* 前端新增三種申請表單、我的申請清單、審核中心（分頁籤）。
* Playwright 端到端測試：`SPEC.md` §9.2 驗收情境 2（補打卡覆蓋）。

## Capabilities

### New Capabilities

- `request-submission`: 補打卡、請假、加班三種申請單的建立、驗證與本人查詢；請假時數計算規則。
- `request-review`: 審核狀態機、審核權限（部門範圍與禁止自審）、待審清單。
- `attendance-override`: 補打卡核准後對出勤紀錄的 UPSERT 覆蓋行為與交易邊界。

### Modified Capabilities

（無。本 change 複用 `attendance-punch` 提供的純函式與 `upsertAttendance()`，但不改變其對外行為。）

## Impact

**新增檔案（後端）**

```
backend/src/routes/punchRequest.routes.js      backend/src/routes/leaveRequest.routes.js
backend/src/routes/overtimeRequest.routes.js
backend/src/controllers/punchRequest.controller.js
backend/src/controllers/leaveRequest.controller.js
backend/src/controllers/overtimeRequest.controller.js
backend/src/services/requestReview.service.js  （共用審核狀態機）
backend/src/services/punchRequest.service.js   backend/src/services/leaveRequest.service.js
backend/src/services/overtimeRequest.service.js
backend/src/services/leaveHours.service.js     （逐日交集時數計算，純函式）
backend/src/repositories/request.repository.js
backend/src/validators/request.schema.js
backend/tests/punchRequest.upsert.test.js      backend/tests/punchRequest.test.js
backend/tests/leaveRequest.hours.test.js       backend/tests/overtimeRequest.test.js
backend/tests/requestReview.permission.test.js
```

**新增檔案（前端）**

```
frontend/src/api/requests.api.js
frontend/src/components/RequestStatusBadge.jsx frontend/src/components/RequestTable.jsx
frontend/src/components/ReviewDialog.jsx
frontend/src/pages/requests/PunchRequestPage.jsx
frontend/src/pages/requests/LeaveRequestPage.jsx
frontend/src/pages/requests/OvertimeRequestPage.jsx
frontend/src/pages/requests/MyRequestsPage.jsx
frontend/src/pages/review/ReviewCenterPage.jsx
frontend/src/components/ReviewDialog.test.jsx
e2e/punchRequest.spec.js
```

**修改檔案**：`backend/src/app.js`、`frontend/src/routes.jsx`、`frontend/src/components/AppShell.jsx`。

**複用既有實作**：`attendance-punch` 的 `judgeStatus()`、`calculateWorkHours()`、`attendance.repository.upsertAttendance()`；`auth-and-rbac` 的四組授權原語。
