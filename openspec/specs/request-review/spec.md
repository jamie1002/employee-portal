# request-review

## Purpose

定義補打卡、請假、加班三種申請單的統一審核狀態機、審核權限範圍（主管限本部門、管理者全公司、禁止自審）、待審清單查詢，以及前端審核中心頁面的互動行為。

## Requirements

### Requirement: 審核狀態機

系統 SHALL 以統一的狀態機處理三種申請單的審核，僅允許自 `pending` 轉為 `approved` 或 `rejected`。

#### Scenario: 核准待審申請

- **WHEN** 具權限者對 `status = 'pending'` 的申請執行核准
- **THEN** 回應 **200**，`status` 變為 `approved`，`reviewer_id` 為審核者、`reviewed_at` 為當前時間

#### Scenario: 駁回待審申請並填寫備註

- **WHEN** 具權限者對待審申請執行駁回並提供 `review_note`
- **THEN** 回應 **200**，`status` 變為 `rejected` 且 `review_note` 被保存

#### Scenario: 駁回未填備註

- **WHEN** 執行駁回但未提供 `review_note`
- **THEN** 回應 **400**，訊息說明駁回必須填寫原因

#### Scenario: 重複審核已核准的申請

- **WHEN** 對 `status = 'approved'` 的申請再次執行審核
- **THEN** 回應 **409**，原有的審核結果不被覆蓋

#### Scenario: 重複審核已駁回的申請

- **WHEN** 對 `status = 'rejected'` 的申請再次執行審核
- **THEN** 回應 **409**

#### Scenario: 審核不存在的申請

- **WHEN** 審核的申請單 id 不存在
- **THEN** 回應 **404**

#### Scenario: 審核動作值不合法

- **WHEN** 送出的動作非 `approve` 或 `reject`
- **THEN** 回應 **400**

### Requirement: 審核權限範圍

系統 SHALL 限制 `manager` 僅能審核所屬部門成員的申請，`admin` 可審核全公司，且任何角色皆不得審核自己送出的申請。

#### Scenario: 主管審核同部門申請

- **WHEN** `manager` 審核與自己相同部門成員的申請
- **THEN** 操作成功，回應 **200**

#### Scenario: 主管審核跨部門申請

- **WHEN** `manager` 審核不同部門成員的申請
- **THEN** 回應 **403**，申請狀態未變更

#### Scenario: 管理者審核任意部門

- **WHEN** `admin` 審核任何部門成員的申請
- **THEN** 操作成功，回應 **200**

#### Scenario: 員工執行審核

- **WHEN** `employee` 呼叫任一審核端點
- **THEN** 回應 **403**

#### Scenario: 主管審核自己的申請

- **WHEN** `manager` 審核 `user_id` 等於自己的申請
- **THEN** 回應 **403**

#### Scenario: 管理者審核自己的申請

- **WHEN** `admin` 審核 `user_id` 等於自己的申請
- **THEN** 回應 **403**（禁止自審對所有角色一致適用）

### Requirement: 待審清單

系統 SHALL 為三種申請單各提供 `GET .../pending`，依審核者的權限範圍回傳待審申請。

#### Scenario: 主管取得待審清單

- **WHEN** `manager` 呼叫待審清單
- **THEN** 回應 **200**，僅含**所屬部門**成員的 `pending` 申請，且**不含**自己送出的申請

#### Scenario: 管理者取得待審清單

- **WHEN** `admin` 呼叫待審清單
- **THEN** 回應 **200**，含全公司的 `pending` 申請，但**不含**自己送出的申請

#### Scenario: 清單包含申請人資訊

- **WHEN** 取得待審清單
- **THEN** 每筆結果包含申請人姓名與部門名稱，供審核者判斷

#### Scenario: 員工取得待審清單

- **WHEN** `employee` 呼叫待審清單
- **THEN** 回應 **403**

#### Scenario: 無待審申請

- **WHEN** 權限範圍內沒有待審申請
- **THEN** 回應 **200** 且結果為空陣列（非 404）

### Requirement: 前端審核中心

前端 SHALL 提供審核中心頁面，以分頁籤呈現三種申請的待審清單，並於審核後即時更新。

#### Scenario: 分頁籤與待審數量

- **WHEN** 具審核權限者進入審核中心
- **THEN** 顯示補打卡、請假、加班三個分頁籤，各自標示待審數量

#### Scenario: 核准後即時移除

- **WHEN** 審核者核准一筆申請
- **THEN** 該筆自待審清單移除且待審數量減一，不需重新整理頁面

#### Scenario: 駁回需填寫備註

- **WHEN** 審核者點擊駁回
- **THEN** 彈出對話框要求填寫駁回原因，未填寫時送出按鈕維持停用

#### Scenario: 審核衝突的提示

- **WHEN** 審核請求回應 409（該申請已被他人審核）
- **THEN** 顯示繁體中文提示並重新載入待審清單，使畫面與後端一致

#### Scenario: 員工不顯示審核中心

- **WHEN** `employee` 檢視側邊導覽
- **THEN** 不顯示審核中心項目，直接輸入網址亦無法存取內容
