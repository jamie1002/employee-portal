# authorization

## Purpose

定義員工入口網站的授權控制機制，涵蓋身分驗證中介層、角色權限中介層、部門範圍限制、禁止自審規則，以及 RBAC 矩陣與 `SPEC.md` §3 權限矩陣的一致性，確保各端點的存取控制符合角色與部門邊界。

## Requirements

### Requirement: 身分驗證中介層

系統 SHALL 提供 `authenticate` middleware，解析並驗證 Bearer token，並將使用者身分掛載於請求物件供後續處理使用。

#### Scenario: 有效 token

- **WHEN** 請求帶有有效的 `Authorization: Bearer <token>`
- **THEN** `req.user` 被設為 `{ id, role, department_id }`，請求繼續處理

#### Scenario: 缺少或無效 token

- **WHEN** 請求未帶 token、token 格式錯誤、簽章不符或已過期
- **THEN** 回應 **401**，請求不進入後續 handler

#### Scenario: 使用者已被刪除

- **WHEN** token 有效但其對應的使用者已不存在於資料庫
- **THEN** 回應 **401**

### Requirement: 角色權限中介層

系統 SHALL 提供 `authorize(...roles)` middleware，限制端點僅特定角色可存取。

#### Scenario: 角色符合

- **WHEN** `admin` 角色存取以 `authorize('admin')` 保護的端點
- **THEN** 請求繼續處理

#### Scenario: 角色不符

- **WHEN** `employee` 角色存取以 `authorize('admin')` 保護的端點
- **THEN** 回應 **403**

#### Scenario: 多角色允許

- **WHEN** `manager` 角色存取以 `authorize('admin', 'manager')` 保護的端點
- **THEN** 請求繼續處理

#### Scenario: 中介層順序

- **WHEN** 未帶 token 存取同時套用 `authenticate` 與 `authorize` 的端點
- **THEN** 回應 **401**（而非 403），確認 `authenticate` 先於 `authorize` 執行

### Requirement: 部門範圍限制

系統 SHALL 提供部門範圍檢查，使 `manager` 僅能對所屬部門成員的資料執行操作，`admin` 則不受此限。

#### Scenario: 主管操作同部門成員

- **WHEN** `manager` 對與自己相同 `department_id` 的成員資料執行受保護操作
- **THEN** 操作被允許

#### Scenario: 主管操作跨部門成員

- **WHEN** `manager` 對不同 `department_id` 的成員資料執行受保護操作
- **THEN** 回應 **403**

#### Scenario: 管理者不受部門限制

- **WHEN** `admin` 對任何部門的成員資料執行操作
- **THEN** 操作被允許

#### Scenario: 目標對象無所屬部門

- **WHEN** `manager` 對 `department_id` 為 `NULL` 的成員執行操作
- **THEN** 回應 **403**（無法確認同部門，一律拒絕）

### Requirement: 禁止自審規則

系統 SHALL 禁止任何角色審核自己送出的申請單，此規則對 `admin` 同樣適用。

#### Scenario: 審核自己的申請

- **WHEN** 使用者對 `user_id` 等於自己的申請單執行審核操作
- **THEN** 回應 **403**，訊息說明不得審核自己送出的申請

#### Scenario: 管理者亦受限

- **WHEN** `admin` 對自己送出的申請單執行審核
- **THEN** 回應 **403**

### Requirement: RBAC 矩陣端點對照

系統 SHALL 使各端點的存取控制與 `SPEC.md` §3 的權限矩陣一致。

#### Scenario: 員工檢視全公司資料

- **WHEN** `employee` 呼叫僅供 `admin` 檢視全公司資料的端點
- **THEN** 回應 **403**

#### Scenario: 主管檢視部門成員

- **WHEN** `manager` 呼叫檢視部門成員基本資料的端點
- **THEN** 回應 **200**，且結果僅含所屬部門成員

#### Scenario: 員工存取系統設定

- **WHEN** `employee` 或 `manager` 呼叫系統設定的寫入端點
- **THEN** 回應 **403**
