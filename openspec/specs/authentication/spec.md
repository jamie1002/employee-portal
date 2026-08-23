# authentication

## Purpose

定義員工入口網站的身分驗證機制，涵蓋帳號密碼登入、JWT 簽發與驗證、取得當前使用者狀態、修改密碼與首次登入狀態解除，以及密碼雜湊實作，確保使用者身分驗證安全且不洩漏敏感資訊。

## Requirements

### Requirement: 帳號密碼登入

系統 SHALL 提供 `POST /api/auth/login`，以電子郵件與密碼驗證身分，成功時簽發 JWT。

#### Scenario: 登入成功

- **WHEN** 以正確的電子郵件與密碼呼叫 `POST /api/auth/login`
- **THEN** 回應 **200**，內容包含 JWT token 與使用者資訊（`id`、`name`、`email`、`role`、`department_id`、`is_first_login`），且**不包含** `password_hash`

#### Scenario: 密碼錯誤

- **WHEN** 以存在的電子郵件搭配錯誤密碼呼叫登入
- **THEN** 回應 **401**

#### Scenario: 帳號不存在

- **WHEN** 以不存在的電子郵件呼叫登入
- **THEN** 回應 **401**，且錯誤訊息與「密碼錯誤」情境**完全相同**，不得洩漏該電子郵件是否已註冊

#### Scenario: 缺少必填欄位

- **WHEN** 請求缺少 `email` 或 `password`
- **THEN** 回應 **400**，並指出缺少的欄位

#### Scenario: 電子郵件大小寫不敏感

- **WHEN** 以 `ADMIN@DEMO.COM` 登入且資料庫中儲存為 `admin@demo.com`
- **THEN** 登入成功，回應 **200**

### Requirement: JWT 簽發與驗證

系統 SHALL 以 `jsonwebtoken` 簽發與驗證 token，payload 僅承載授權所需的最小資訊。

#### Scenario: Token payload 內容

- **WHEN** 解碼登入所簽發的 token
- **THEN** payload 僅包含 `id`、`role`、`department_id` 與標準時間欄位，**不含**密碼雜湊或電子郵件以外的個資

#### Scenario: Token 過期

- **WHEN** 以已超過 `JWT_EXPIRES_IN` 的 token 呼叫受保護端點
- **THEN** 回應 **401**，錯誤訊息指出登入已逾期

#### Scenario: Token 簽章遭竄改

- **WHEN** 以簽章不符的 token 呼叫受保護端點
- **THEN** 回應 **401**

### Requirement: 取得當前使用者

系統 SHALL 提供 `GET /api/auth/me`，回傳目前 token 對應的使用者最新狀態，作為前端判斷首次登入的唯一依據。

#### Scenario: 取得成功

- **WHEN** 帶有效 token 呼叫 `GET /api/auth/me`
- **THEN** 回應 **200**，內容為該使用者的最新資料，包含**從資料庫即時讀取**的 `is_first_login`

#### Scenario: 未帶 token

- **WHEN** 未帶 `Authorization` 標頭呼叫 `GET /api/auth/me`
- **THEN** 回應 **401**

#### Scenario: 標頭格式錯誤

- **WHEN** `Authorization` 標頭不符合 `Bearer <token>` 格式
- **THEN** 回應 **401**

### Requirement: 修改密碼與首次登入狀態解除

系統 SHALL 提供 `POST /api/auth/change-password`，並在單一 UPDATE 語句內同時更新密碼雜湊與 `is_first_login`，避免使用者被困在強制改密碼流程中。

#### Scenario: 修改成功

- **WHEN** 已登入使用者提供正確的舊密碼與符合強度規則的新密碼
- **THEN** 回應 **200**，`password_hash` 更新為新密碼的雜湊，且 `is_first_login` 變為 `false`

#### Scenario: 兩個欄位在同一語句內更新

- **WHEN** 檢視修改密碼的實作
- **THEN** `password_hash` 與 `is_first_login = false` 在**同一個 UPDATE 語句**中完成，並以 `RETURNING` 確認影響列數為 1

#### Scenario: 舊密碼失效

- **WHEN** 修改密碼成功後，以舊密碼嘗試登入
- **THEN** 回應 **401**

#### Scenario: 新密碼可登入

- **WHEN** 修改密碼成功後，以新密碼登入
- **THEN** 回應 **200**，且回傳的 `is_first_login` 為 `false`

#### Scenario: 舊密碼錯誤

- **WHEN** 提供的舊密碼不正確
- **THEN** 回應 **401**，密碼未被變更

#### Scenario: 新密碼強度不足

- **WHEN** 新密碼少於 8 碼，或未同時包含英文字母與數字
- **THEN** 回應 **400**，訊息以繁體中文說明密碼規則

#### Scenario: 新密碼與舊密碼相同

- **WHEN** 新密碼與目前密碼相同
- **THEN** 回應 **400**，訊息說明新密碼不得與目前密碼相同

#### Scenario: 未登入時呼叫

- **WHEN** 未帶有效 token 呼叫修改密碼
- **THEN** 回應 **401**

### Requirement: 密碼雜湊實作

系統 SHALL 使用 `bcryptjs` 進行密碼雜湊與比對，任何情況下皆不得儲存或回傳明文密碼。

#### Scenario: 雜湊格式

- **WHEN** 建立或更新任一使用者密碼後檢視 `password_hash`
- **THEN** 其為 bcrypt 格式（`$2a$` 或 `$2b$` 開頭）且 cost 為 10

#### Scenario: 回應不含敏感欄位

- **WHEN** 呼叫任一回傳使用者資料的端點
- **THEN** 回應內容不包含 `password_hash` 欄位
