# attendance-punch

## Purpose

定義員工出勤打卡機制，涵蓋上班／下班打卡、遲到判定規則、以台北時區推導營業日、工時計算、個人與全公司出勤紀錄查詢，以及前端打卡面板的即時互動行為。

## Requirements

### Requirement: 上班打卡

系統 SHALL 提供 `POST /api/attendance/punch-in`，記錄當前時間為使用者當日的上班打卡時間，並依系統設定自動判定出勤狀態。

#### Scenario: 首次上班打卡

- **WHEN** 當日尚無出勤紀錄的使用者呼叫上班打卡
- **THEN** 回應 **201**，建立一筆出勤紀錄，`punch_in_time` 為當前時間、`punch_date` 為台北時區的當日、`status` 依遲到規則判定

#### Scenario: 重複上班打卡

- **WHEN** 當日已有 `punch_in_time` 的使用者再次呼叫上班打卡
- **THEN** 回應 **409**，訊息以繁體中文說明今日已完成上班打卡，且原紀錄不被覆蓋

#### Scenario: 未登入

- **WHEN** 未帶有效 token 呼叫上班打卡
- **THEN** 回應 **401**

#### Scenario: 打卡對象恆為本人

- **WHEN** 請求主體中夾帶其他使用者的 `user_id`
- **THEN** 系統忽略該欄位，一律以 token 中的 `id` 為打卡對象

### Requirement: 遲到判定規則

系統 SHALL 依 `system_settings` 的表定上班時間與寬限分鐘數判定出勤狀態，判定邊界為「等於截止時刻仍視為正常」。

#### Scenario: 寬限期內打卡

- **WHEN** 表定上班 `09:00`、寬限 `10` 分鐘，使用者於台北時間 `09:05:00` 打卡
- **THEN** `status` 為 `normal`

#### Scenario: 恰好等於截止時刻

- **WHEN** 表定上班 `09:00`、寬限 `10` 分鐘，使用者於台北時間 `09:10:00` 打卡
- **THEN** `status` 為 `normal`

#### Scenario: 超過截止時刻一秒

- **WHEN** 表定上班 `09:00`、寬限 `10` 分鐘，使用者於台北時間 `09:10:01` 打卡
- **THEN** `status` 為 `late`

#### Scenario: 提早打卡

- **WHEN** 表定上班 `09:00`，使用者於台北時間 `08:30:00` 打卡
- **THEN** `status` 為 `normal`

#### Scenario: 設定變更即時生效

- **WHEN** 管理者將寬限分鐘數由 `10` 改為 `0` 後，使用者於 `09:05` 打卡
- **THEN** `status` 為 `late`（判定讀取當下的設定，不使用快取的舊值）

### Requirement: 營業日以台北時區推導

系統 SHALL 以 `APP_TIMEZONE`（預設 `Asia/Taipei`）推導 `punch_date`，不得使用伺服器的 UTC 日期。

#### Scenario: 台北清晨打卡

- **WHEN** 伺服器 UTC 時間為某日 `23:30`（對應台北時間隔日 `07:30`），使用者打卡
- **THEN** `punch_date` 為**台北時區的隔日**日期，而非 UTC 當日

#### Scenario: 台北深夜打卡

- **WHEN** 伺服器 UTC 時間為某日 `15:30`（對應台北時間同日 `23:30`），使用者打卡
- **THEN** `punch_date` 為台北時區的同日日期

### Requirement: 下班打卡與工時計算

系統 SHALL 提供 `POST /api/attendance/punch-out`，記錄下班時間並計算當日實際工時。

#### Scenario: 正常下班打卡

- **WHEN** 當日已完成上班打卡的使用者呼叫下班打卡
- **THEN** 回應 **200**，`punch_out_time` 更新為當前時間，`work_hours` 為上下班時間差並四捨五入至小數點後兩位

#### Scenario: 尚未上班即下班

- **WHEN** 當日無出勤紀錄或 `punch_in_time` 為空時呼叫下班打卡
- **THEN** 回應 **400**，訊息說明尚未完成上班打卡

#### Scenario: 重複下班打卡

- **WHEN** 當日已有 `punch_out_time` 的使用者再次呼叫下班打卡
- **THEN** 回應 **409**，原時間不被覆蓋

#### Scenario: 工時計算精度

- **WHEN** 上班 `09:00:00`、下班 `18:30:00`
- **THEN** `work_hours` 為 `9.50`

### Requirement: 個人出勤紀錄查詢

系統 SHALL 提供 `GET /api/attendance/me` 與 `GET /api/attendance/today`，讓使用者查詢本人的出勤資料。

#### Scenario: 查詢個人紀錄

- **WHEN** 使用者呼叫 `GET /api/attendance/me`
- **THEN** 回應 **200**，僅回傳本人的出勤紀錄，依 `punch_date` 由新到舊排序

#### Scenario: 日期區間篩選與分頁

- **WHEN** 帶入 `start_date`、`end_date`、`page`、`page_size` 查詢
- **THEN** 回應 **200**，結果限於指定區間，並包含總筆數以供前端分頁

#### Scenario: 查詢今日狀態

- **WHEN** 使用者呼叫 `GET /api/attendance/today`
- **THEN** 回應 **200**，內容包含今日是否已上班打卡、是否已下班打卡、當前狀態與工時；當日無紀錄時各欄位為空值而非回傳 404

#### Scenario: 無法查詢他人紀錄

- **WHEN** 使用者在查詢參數中指定其他人的 `user_id`
- **THEN** 系統忽略該參數，僅回傳本人紀錄

### Requirement: 全公司出勤檢視

系統 SHALL 提供 `GET /api/attendance` 供 `admin` 檢視全公司出勤紀錄。

#### Scenario: 管理者檢視全公司

- **WHEN** `admin` 呼叫 `GET /api/attendance`
- **THEN** 回應 **200**，回傳所有使用者的出勤紀錄，每筆含使用者姓名與部門名稱

#### Scenario: 依使用者或部門篩選

- **WHEN** `admin` 帶入 `user_id` 或 `department_id` 查詢
- **THEN** 回應 **200**，結果依條件篩選

#### Scenario: 非管理者存取

- **WHEN** `employee` 或 `manager` 呼叫 `GET /api/attendance`
- **THEN** 回應 **403**

### Requirement: 前端打卡面板

前端 SHALL 於儀表板提供打卡面板，即時反映今日打卡狀態，並防止重複送出。

#### Scenario: 尚未打卡的狀態

- **WHEN** 使用者當日尚未打卡時開啟儀表板
- **THEN** 顯示「上班打卡」按鈕為可用、「下班打卡」按鈕為停用，狀態卡顯示尚未打卡

#### Scenario: 已上班未下班的狀態

- **WHEN** 使用者已完成上班打卡
- **THEN** 「上班打卡」按鈕停用並顯示打卡時間與狀態徽章（正常／遲到），「下班打卡」按鈕啟用

#### Scenario: 打卡後即時更新

- **WHEN** 使用者點擊上班打卡且請求成功
- **THEN** 面板不需重新整理頁面即顯示新的打卡時間與狀態

#### Scenario: 打卡失敗的提示

- **WHEN** 打卡請求回應 409
- **THEN** 顯示繁體中文錯誤提示，並重新取得今日狀態使畫面與後端一致

#### Scenario: 送出中防重複點擊

- **WHEN** 打卡請求進行中再次點擊按鈕
- **THEN** 不重複送出請求
