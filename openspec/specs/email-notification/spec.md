# email-notification

## Purpose

定義系統於 SMTP 未設定或發送失敗時的容錯行為，以及帳號建立通知信的內容規範。

## Requirements

### Requirement: SMTP 未設定時的容錯

系統 SHALL 在 SMTP 環境變數未設定時，以主控台輸出模擬發信並讓呼叫端的 API 正常完成，不得中斷請求。

#### Scenario: 未設定 SMTP 仍能建立帳號

- **WHEN** `SMTP_HOST`、`SMTP_USER` 或 `SMTP_PASS` 未設定，`admin` 建立新員工帳號
- **THEN** 回應 **201**，帳號成功建立

#### Scenario: 模擬發信的輸出

- **WHEN** SMTP 未設定而系統嘗試發信
- **THEN** 以繁體中文於伺服器日誌輸出模擬發信訊息，內容包含收件者、主旨與信件內文摘要

#### Scenario: 模擬發信的回傳值

- **WHEN** 呼叫 mailer 且 SMTP 未設定
- **THEN** mailer 回傳成功結果並標示 `simulated: true`，呼叫端不需區分處理

### Requirement: SMTP 發送失敗的容錯

系統 SHALL 在 SMTP 已設定但發送失敗時記錄錯誤，且不得使呼叫端的 API 回傳失敗。

#### Scenario: 發送逾時或認證失敗

- **WHEN** SMTP 已設定但連線逾時或認證失敗，`admin` 建立新員工帳號
- **THEN** 回應仍為 **201**，帳號成功建立

#### Scenario: 錯誤被記錄

- **WHEN** 發信失敗
- **THEN** 完整錯誤寫入伺服器日誌，但不出現在 API 回應中

#### Scenario: 發信不阻塞主要流程

- **WHEN** 發信耗時較久
- **THEN** 建立帳號的回應不因等待發信而顯著延遲

### Requirement: 帳號建立通知信內容

系統 SHALL 於建立員工帳號後發送通知信，內容以繁體中文撰寫。

#### Scenario: 通知信內容

- **WHEN** 新帳號建立成功
- **THEN** 通知信包含收件者姓名、登入用的電子郵件、系統網址，以及「首次登入需修改密碼」的提示

#### Scenario: 通知信不含明文密碼

- **WHEN** 檢視通知信內容
- **THEN** 內容**不包含**帳號的明文密碼

#### Scenario: 建立失敗不發信

- **WHEN** 帳號建立因驗證失敗或電子郵件重複而未成功
- **THEN** 不發送任何通知信
