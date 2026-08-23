# system-settings

## Purpose

定義全系統共用設定（目前為考勤相關設定）的讀取與維護機制，涵蓋表定上下班時間、遲到寬限期的儲存、驗證規則，以及僅限管理者存取的前端設定頁面。

## Requirements

### Requirement: 讀取考勤設定

系統 SHALL 提供 `GET /api/settings`，供已登入使用者取得表定上下班時間與遲到寬限期。

#### Scenario: 已登入者讀取

- **WHEN** 任一已登入使用者呼叫 `GET /api/settings`
- **THEN** 回應 **200**，內容包含 `work_start_time`、`work_end_time`、`grace_period_minutes`

#### Scenario: 未登入者讀取

- **WHEN** 未帶 token 呼叫 `GET /api/settings`
- **THEN** 回應 **401**

#### Scenario: 設定恆為單一筆

- **WHEN** 讀取設定
- **THEN** 回傳單一設定物件而非陣列，資料庫中設定列數恆為 1

### Requirement: 維護考勤設定

系統 SHALL 提供 `PUT /api/settings` 供 `admin` 修改考勤設定，修改後立即影響後續的遲到判定。

#### Scenario: 管理者修改成功

- **WHEN** `admin` 呼叫 `PUT /api/settings` 送出合法的時間與寬限分鐘數
- **THEN** 回應 **200**，回傳更新後的設定

#### Scenario: 非管理者修改

- **WHEN** `manager` 或 `employee` 呼叫 `PUT /api/settings`
- **THEN** 回應 **403**，設定未被變更

#### Scenario: 下班時間早於上班時間

- **WHEN** 送出的 `work_end_time` 早於或等於 `work_start_time`
- **THEN** 回應 **400**，訊息說明下班時間必須晚於上班時間

#### Scenario: 寬限分鐘數超出合理範圍

- **WHEN** 送出的 `grace_period_minutes` 為負數或大於 `240`
- **THEN** 回應 **400**

#### Scenario: 時間格式錯誤

- **WHEN** 送出的時間非 `HH:mm` 格式
- **THEN** 回應 **400**

### Requirement: 前端考勤設定頁

前端 SHALL 提供僅限 `admin` 存取的考勤設定頁面，表單驗證規則與後端一致。

#### Scenario: 管理者開啟設定頁

- **WHEN** `admin` 進入考勤設定頁
- **THEN** 表單載入當前設定值，可修改並儲存

#### Scenario: 非管理者存取

- **WHEN** `employee` 或 `manager` 嘗試進入考勤設定頁
- **THEN** 頁面不顯示設定內容，導覽列亦不顯示該項目

#### Scenario: 前後端驗證訊息一致

- **WHEN** 使用者輸入下班時間早於上班時間
- **THEN** 前端顯示的錯誤訊息與後端回傳的訊息語意一致，不出現兩套矛盾的說法
