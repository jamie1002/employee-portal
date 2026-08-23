# user-management

## Purpose

定義員工帳號與部門的建立、查詢、修改、刪除，以及對應的前端管理頁面權限規則。

## Requirements

### Requirement: 建立員工帳號

系統 SHALL 提供 `POST /api/users` 供 `admin` 建立員工帳號，新帳號的 `is_first_login` 預設為 `true`。

#### Scenario: 建立成功

- **WHEN** `admin` 送出姓名、電子郵件、角色、部門與初始密碼
- **THEN** 回應 **201**，帳號建立且 `is_first_login` 為 `true`、`password_hash` 為 bcrypt 雜湊，回應**不含** `password_hash`

#### Scenario: 電子郵件重複

- **WHEN** 建立的電子郵件已存在
- **THEN** 回應 **409**，訊息以繁體中文說明該電子郵件已被使用

#### Scenario: 角色不合法

- **WHEN** `role` 非 `admin`／`manager`／`employee` 之一
- **THEN** 回應 **400**

#### Scenario: 部門不存在

- **WHEN** 指定的 `department_id` 不存在
- **THEN** 回應 **400**

#### Scenario: 非管理者建立帳號

- **WHEN** `manager` 或 `employee` 呼叫建立帳號
- **THEN** 回應 **403**

#### Scenario: 建立後可用初始密碼登入

- **WHEN** 新建立的帳號以初始密碼登入
- **THEN** 登入成功且回傳的 `is_first_login` 為 `true`，前端據此導向修改密碼頁

### Requirement: 修改與刪除員工帳號

系統 SHALL 提供 `PUT /api/users/:id` 與 `DELETE /api/users/:id` 供 `admin` 維護帳號。

#### Scenario: 修改成功

- **WHEN** `admin` 修改員工的姓名、角色或部門
- **THEN** 回應 **200**，回傳更新後的資料

#### Scenario: 修改為已存在的電子郵件

- **WHEN** 修改後的電子郵件與其他帳號重複
- **THEN** 回應 **409**

#### Scenario: 刪除帳號

- **WHEN** `admin` 刪除一個員工帳號
- **THEN** 回應 **200** 或 **204**，該帳號無法再登入

#### Scenario: 管理者刪除自己

- **WHEN** `admin` 刪除自己的帳號
- **THEN** 回應 **400**，訊息說明不得刪除自己的帳號

#### Scenario: 刪除不存在的帳號

- **WHEN** 刪除的 id 不存在
- **THEN** 回應 **404**

#### Scenario: 非管理者修改或刪除

- **WHEN** `manager` 或 `employee` 呼叫修改或刪除
- **THEN** 回應 **403**

### Requirement: 員工查詢與部門成員檢視

系統 SHALL 提供 `GET /api/users`，`admin` 可查詢全公司、`manager` 僅可查詢所屬部門成員。

#### Scenario: 管理者查詢全公司

- **WHEN** `admin` 呼叫 `GET /api/users`
- **THEN** 回應 **200**，回傳全部帳號，每筆含姓名、電子郵件、角色與部門名稱，且**不含** `password_hash`

#### Scenario: 主管查詢部門成員

- **WHEN** `manager` 呼叫 `GET /api/users`
- **THEN** 回應 **200**，結果**僅含所屬部門**成員，即使未指定篩選參數

#### Scenario: 主管嘗試查詢其他部門

- **WHEN** `manager` 帶入其他部門的 `department_id` 查詢
- **THEN** 回應 **403**，或結果仍僅含所屬部門成員

#### Scenario: 員工查詢

- **WHEN** `employee` 呼叫 `GET /api/users`
- **THEN** 回應 **403**

### Requirement: 部門管理

系統 SHALL 提供部門的查詢與維護端點，維護操作限 `admin`。

#### Scenario: 查詢部門清單

- **WHEN** `admin` 或 `manager` 呼叫 `GET /api/departments`
- **THEN** 回應 **200**，回傳部門清單含主管姓名與成員人數

#### Scenario: 建立與修改部門

- **WHEN** `admin` 建立部門或指定部門主管
- **THEN** 回應 **201** 或 **200**，變更生效

#### Scenario: 指定非主管角色為部門主管

- **WHEN** 將 `role` 為 `employee` 的使用者指定為部門主管
- **THEN** 回應 **400**，訊息說明部門主管必須具備 `manager` 或 `admin` 角色

#### Scenario: 刪除仍有成員的部門

- **WHEN** `admin` 刪除一個仍有成員的部門
- **THEN** 回應 **200**，該部門成員的 `department_id` 被設為 `NULL`，成員本身保留

#### Scenario: 非管理者維護部門

- **WHEN** `manager` 或 `employee` 呼叫部門的建立、修改或刪除
- **THEN** 回應 **403**

### Requirement: 前端員工管理頁

前端 SHALL 提供員工管理頁（限 `admin`）與部門成員頁（限 `manager`）。

#### Scenario: 管理者頁面功能

- **WHEN** `admin` 進入員工管理頁
- **THEN** 可檢視全部員工、建立新帳號、修改與刪除，操作後清單即時更新

#### Scenario: 主管頁面唯讀

- **WHEN** `manager` 進入部門成員頁
- **THEN** 僅能檢視所屬部門成員的基本資料，**不顯示**建立、修改與刪除操作

#### Scenario: 員工無法存取

- **WHEN** `employee` 檢視側邊導覽
- **THEN** 不顯示員工管理與部門成員項目，直接輸入網址亦無內容
