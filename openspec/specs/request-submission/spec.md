# request-submission

## Purpose

定義員工提出補打卡、請假、加班三種申請單的建立規則，包含欄位驗證、時數計算（請假逐工作日交集、加班區間長度）、個人申請查詢，以及前端申請表單的即時互動行為。

## Requirements

### Requirement: 補打卡申請建立

系統 SHALL 提供 `POST /api/punch-requests`，讓使用者針對特定日期提出補打卡申請。

#### Scenario: 建立補上班卡申請

- **WHEN** 使用者送出 `type = 'in'`、指定 `target_date`、`requested_in_time` 與理由
- **THEN** 回應 **201**，申請單建立且 `status` 為 `pending`、`user_id` 為當前使用者

#### Scenario: 建立補上下班卡申請

- **WHEN** 使用者送出 `type = 'both'` 並同時提供 `requested_in_time` 與 `requested_out_time`
- **THEN** 回應 **201**

#### Scenario: 類型與時間欄位不符

- **WHEN** `type = 'in'` 但未提供 `requested_in_time`，或 `type = 'both'` 但僅提供其中一個時間
- **THEN** 回應 **400**，訊息說明該類型所需的時間欄位

#### Scenario: 補打卡日期為未來

- **WHEN** `target_date` 晚於今日（台北時區）
- **THEN** 回應 **400**，訊息說明不得為未來日期

#### Scenario: 下班時間早於上班時間

- **WHEN** `type = 'both'` 且 `requested_out_time` 早於或等於 `requested_in_time`
- **THEN** 回應 **400**

#### Scenario: 缺少申請理由

- **WHEN** 未提供 `reason` 或為空字串
- **THEN** 回應 **400**

#### Scenario: 申請人恆為本人

- **WHEN** 請求主體夾帶其他使用者的 `user_id`
- **THEN** 系統忽略該欄位，申請單的 `user_id` 為 token 對應的使用者

### Requirement: 請假申請建立與時數計算

系統 SHALL 提供 `POST /api/leave-requests`，並在建立時以逐工作日交集的方式計算請假總時數。

#### Scenario: 建立請假申請

- **WHEN** 使用者送出假別、開始時間、結束時間與理由
- **THEN** 回應 **201**，`hours` 為系統計算的時數，`status` 為 `pending`

#### Scenario: 單日全天請假

- **WHEN** 表定工時為 `09:00`–`18:00`，請假區間為某個工作日的 `09:00`–`18:00`
- **THEN** `hours` 為 `9`

#### Scenario: 單日部分時段請假

- **WHEN** 請假區間為某個工作日的 `13:00`–`17:00`
- **THEN** `hours` 為 `4`

#### Scenario: 跨週末請假排除週六日

- **WHEN** 請假區間自週五 `09:00` 至下週一 `18:00`，表定工時為 `09:00`–`18:00`
- **THEN** `hours` 為 `18`（僅計入週五與週一各 9 小時，週六與週日不計）

#### Scenario: 請假區間超出表定工時

- **WHEN** 請假區間為某個工作日的 `07:00`–`20:00`，表定工時為 `09:00`–`18:00`
- **THEN** `hours` 為 `9`（僅計入與表定工時的交集）

#### Scenario: 請假區間完全落在週末

- **WHEN** 請假區間自週六 `09:00` 至週日 `18:00`
- **THEN** 回應 **400**，訊息說明所選區間不含任何工作日

#### Scenario: 結束時間早於開始時間

- **WHEN** `end_time` 早於或等於 `start_time`
- **THEN** 回應 **400**

#### Scenario: 假別不合法

- **WHEN** `leave_type` 非事假、病假、特別休假、公假之一
- **THEN** 回應 **400**

### Requirement: 加班申請建立

系統 SHALL 提供 `POST /api/overtime-requests`，時數為申請區間的長度。

#### Scenario: 建立加班申請

- **WHEN** 使用者送出開始時間、結束時間與加班事由
- **THEN** 回應 **201**，`hours` 為區間長度（四捨五入至小數點後兩位），`status` 為 `pending`

#### Scenario: 加班時數不扣除週末

- **WHEN** 加班區間落在週六 `09:00`–`13:00`
- **THEN** `hours` 為 `4`（加班可於假日進行，不排除週末）

#### Scenario: 結束時間早於開始時間

- **WHEN** `end_time` 早於或等於 `start_time`
- **THEN** 回應 **400**

#### Scenario: 缺少加班事由

- **WHEN** 未提供 `reason`
- **THEN** 回應 **400**

### Requirement: 個人申請查詢

系統 SHALL 為三種申請單各提供 `GET .../me`，僅回傳當前使用者本人的申請。

#### Scenario: 查詢本人申請

- **WHEN** 使用者呼叫任一申請單的 `GET .../me`
- **THEN** 回應 **200**，僅含本人的申請，依建立時間由新到舊排序

#### Scenario: 依狀態篩選

- **WHEN** 帶入 `status=pending` 查詢
- **THEN** 回應 **200**，結果僅含待審核的申請

#### Scenario: 回應包含審核資訊

- **WHEN** 查詢已審核的申請
- **THEN** 每筆結果包含 `status`、審核者姓名、`reviewed_at` 與 `review_note`

#### Scenario: 無法查詢他人申請

- **WHEN** 查詢參數中指定其他人的 `user_id`
- **THEN** 系統忽略該參數，僅回傳本人申請

### Requirement: 前端申請表單

前端 SHALL 為三種申請提供表單頁面，驗證規則與後端一致，並即時顯示計算結果。

#### Scenario: 請假時數即時預覽

- **WHEN** 使用者在請假表單中選定開始與結束時間
- **THEN** 表單即時顯示預估時數，且與後端建立後回傳的 `hours` 一致

#### Scenario: 補打卡類型切換欄位

- **WHEN** 使用者將補打卡類型由 `in` 切換為 `both`
- **THEN** 表單顯示 `requested_out_time` 欄位並將其設為必填

#### Scenario: 送出成功後導向

- **WHEN** 申請建立成功
- **THEN** 顯示成功提示並導向「我的申請」清單，新申請出現在列表最上方

#### Scenario: 送出中防重複點擊

- **WHEN** 申請送出請求進行中再次點擊送出
- **THEN** 不重複建立申請單
