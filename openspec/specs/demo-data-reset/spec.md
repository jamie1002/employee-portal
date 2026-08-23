# demo-data-reset

## Purpose

定義展示環境一鍵重置的 API、重置後的資料狀態保證，以及前端重置按鈕的操作流程。

## Requirements

### Requirement: 一鍵重置展示資料

系統 SHALL 提供 `POST /api/demo/reset`，於單一交易內清空業務資料並重新載入完整的展示種子資料。

#### Scenario: 管理者重置成功

- **WHEN** `admin` 呼叫 `POST /api/demo/reset`
- **THEN** 回應 **200**，內容為各資料表的筆數摘要

#### Scenario: 非管理者呼叫

- **WHEN** `manager` 或 `employee` 呼叫重置
- **THEN** 回應 **403**，資料未被變更

#### Scenario: 未登入呼叫

- **WHEN** 未帶 token 呼叫重置
- **THEN** 回應 **401**

#### Scenario: 重置為單一交易

- **WHEN** 重置過程中任一步驟失敗
- **THEN** 全部回滾，資料庫維持重置前的狀態，不出現只清空未重載的中間狀態

### Requirement: 重置後的資料狀態

重置後系統 SHALL 回到與初次 seed 完全相同的狀態，使訪客能重複體驗完整流程。

#### Scenario: 展示帳號回復初始狀態

- **WHEN** 重置完成
- **THEN** `admin@demo.com`、`manager@demo.com`、`employee@demo.com` 三個帳號存在，密碼回復為預設值，且 `is_first_login` 皆回復為 **`true`**

#### Scenario: 髒資料被清除

- **WHEN** 重置前訪客已建立額外的申請單與預約
- **THEN** 重置後這些資料全部消失，僅剩種子資料

#### Scenario: 各表筆數符合預期

- **WHEN** 重置完成
- **THEN** `rooms` 為 4 筆、`system_settings` 為 1 筆，出勤／申請／預約的筆數與種子腳本定義一致

#### Scenario: 序號重置

- **WHEN** 重置後建立新資料
- **THEN** 其 id 自 1 起算（`RESTART IDENTITY` 生效）

#### Scenario: 重置可重複執行

- **WHEN** 連續呼叫重置兩次
- **THEN** 兩次皆成功，且結果狀態相同

#### Scenario: 重置後系統立即可用

- **WHEN** 重置完成後以任一展示帳號登入
- **THEN** 登入成功並被導向修改密碼頁（因 `is_first_login` 為 `true`）

### Requirement: 前端重置按鈕

前端 SHALL 於管理者頁面提供重置按鈕，執行前需二次確認，執行中顯示進度。

#### Scenario: 二次確認

- **WHEN** `admin` 點擊重置按鈕
- **THEN** 彈出確認對話框說明此操作將清除所有非種子資料，確認後才送出請求

#### Scenario: 執行中的狀態

- **WHEN** 重置請求進行中
- **THEN** 按鈕停用並顯示執行中狀態，不可重複觸發

#### Scenario: 完成後的處理

- **WHEN** 重置成功
- **THEN** 顯示繁體中文成功提示與筆數摘要，並因展示帳號的 `is_first_login` 已回復為 `true` 而將當前使用者登出

#### Scenario: 非管理者不顯示

- **WHEN** `manager` 或 `employee` 檢視頁面
- **THEN** 不顯示重置按鈕
