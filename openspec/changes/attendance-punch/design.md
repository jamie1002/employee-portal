## Context

`auth-and-rbac` 已提供 `authenticate` / `authorize` 與前端應用外框、儀表板佔位頁。`bootstrap-foundation` 已提供 `attendances` 資料表（含 `UNIQUE(user_id, punch_date)` 與 `work_hours`）、`system_settings` 資料表，以及 `utils/datetime.js` 的台北時區工具。

本 change 把打卡填進儀表板，並定義 `attendances` 這張表的寫入語意 —— 這個語意會被 `requests-workflow` 的補打卡 UPSERT 直接繼承。

## Goals / Non-Goals

**Goals:**

* 打卡行為正確且防呆：不重複、不越權、狀態即時反映。
* 遲到判定的邊界精確且被測試釘死。
* 營業日推導集中於一處，所有模組共用同一個定義。
* 遲到判定與工時計算抽成純函式，供 `requests-workflow` 直接複用。

**Non-Goals:**

* 不實作補打卡（屬 `requests-workflow`）。
* 不實作缺勤（`absent`）的自動標記排程 —— `SPEC.md` 未要求排程，`absent` 僅保留為狀態值供補打卡與管理者覆寫使用。
* 不實作跨日班別（夜班跨越午夜）。`SPEC.md` 的模型是單一 `punch_date` 對應一天，跨日班別需要不同的資料模型，超出範圍。
* 不實作出勤報表匯出（`SPEC.md` §3 僅要求加班匯出，屬 `demo-and-deploy`）。

## Decisions

### 決策 1：遲到判定抽成純函式，且時間比較在台北時區的當日進行

**做法**：
```js
// judgeStatus(punchInTime, { workStartTime, gracePeriodMinutes }, timezone) -> 'normal' | 'late'
```
函式先把 `punchInTime` 轉為台北時區的當日「時分秒」，與 `workStartTime + gracePeriodMinutes` 比較，`<=` 為 `normal`、`>` 為 `late`。

**為何抽成純函式**：`requests-workflow` 的補打卡核准需要用**同一套規則**重新判定狀態。若邏輯埋在 controller 或 SQL 裡，補打卡就得複製一份，兩份規則遲早分歧 —— 而且分歧時的症狀是「同樣的時間，正常打卡判正常、補打卡判遲到」，這種不一致極難被發現。抽成純函式還讓邊界測試不需要啟動整個 HTTP 層。

**為何在應用層而非 SQL 判定**：SQL 判定（`CASE WHEN punch_in_time::time > ...`）看似簡潔，但時區轉換與 `TIME` 型別的比較在 SQL 中容易寫出隱含依賴 session 時區的版本，且無法針對邊界寫快速的單元測試。

### 決策 2：邊界為 `<=` 而非 `<`

**做法**：`punchInTime <= workStart + grace` 判為 `normal`。

**理由**：「寬限 10 分鐘」的語意是 09:10:00 這一刻仍在寬限之內。若寫成 `<`，則設定寬限 0 分鐘時，09:00:00 整點打卡會被判遲到 —— 這明顯違反直覺，而且是唯一會暴露這個錯誤的情境（一般寬限期不為 0 時，錯誤只影響剛好卡在整秒邊界的極少數紀錄，幾乎測不出來）。

**測試策略**：`09:10:00 → normal`、`09:10:01 → late` 兩點必須成對出現，缺一個就無法區分 `<` 與 `<=`。

### 決策 3：打卡對象一律取自 token，忽略請求主體中的 `user_id`

**做法**：service 只接受 `req.user.id`，請求主體即使帶了 `user_id` 也不解析。

**不這樣做會壞在哪**：若信任請求主體，任何員工都能替他人打卡（水平越權）。這類漏洞不會被權限中介層擋下 —— `authenticate` 只確認「你是誰」，`authorize` 只確認「你是什麼角色」，兩者都不會質疑「你操作的對象是不是你自己」。在打卡與查詢兩處都必須主動忽略。

### 決策 4：重複打卡回 409，並依賴唯一約束作為第二道防線

**做法**：service 先查詢當日紀錄，已存在則拋 409；同時 `INSERT` 若撞上 `UNIQUE(user_id, punch_date)` 的 `23505`，由 errorHandler 轉譯為 409。

**理由**：與場地預約同構的 check-then-act 問題 —— 使用者連點兩下按鈕，兩個請求可能同時查到「今日尚未打卡」。前端的防重複點擊只是體驗優化，不是保證。唯一約束讓第二個請求必定失敗，而錯誤碼轉譯讓它失敗成語意正確的 409 而不是 500。

### 決策 5：`GET /api/attendance/today` 當日無紀錄時回 200 而非 404

**做法**：回傳各欄位為 `null` 的物件，並附 `has_punched_in: false`、`has_punched_out: false`。

**理由**：「今天還沒打卡」是完全正常的狀態，不是錯誤。回 404 會迫使前端把「正常狀態」寫進錯誤處理分支，而錯誤處理分支同時也接住真正的錯誤（網路失敗、401），容易導致「打不開儀表板時顯示成尚未打卡」。用 200 + 明確的布林欄位，前端的判斷是資料驅動而非錯誤驅動。

### 決策 6：`system_settings` 恆為單列，以 CHECK 約束保證

**做法**：資料表以 `id` 固定為 1 並加 CHECK，`PUT /api/settings` 為 UPDATE 而非 INSERT。

**理由**：多列設定會產生「該讀哪一列」的歧義，而這個歧義在正常路徑下看不出來（永遠讀到第一列），只在某次意外插入第二列後才爆發，且症狀是「改了設定沒生效」。用約束讓第二列在物理上不存在。

### 決策 7：工時以四捨五入至小數點後兩位儲存，計算在應用層完成

**做法**：`work_hours = round((punch_out - punch_in) 的小時數, 2)`，寫入 `NUMERIC(5,2)`。

**為何不即時計算**：查詢出勤列表時即時計算需要在 SQL 中做時間差運算並處理 `punch_out_time` 為 NULL 的情況，且補打卡覆蓋後也要重算。存成欄位讓「工時」有單一權威值，補打卡覆蓋時一併更新即可。

**已知代價**：若上下班時間被修改而忘記重算 `work_hours`，資料會不一致。緩解方式是把「寫入出勤紀錄」統一收斂到 repository 的單一函式，由它負責一併計算 `work_hours` —— `requests-workflow` 的 UPSERT 也走同一個函式。

## Risks / Trade-offs

* **不支援跨日班別**：夜班 22:00–06:00 在目前模型下會被記成兩天。`SPEC.md` 的場景是一般辦公室工時，此限制可接受，但須在 README 註明為已知限制而非 bug。
* **`absent` 狀態無自動來源**：沒有排程去標記「當日完全沒打卡」的使用者。`SPEC.md` 未要求，且引入排程會讓本機與雲端環境的行為分歧（Render 免費方案會休眠）。保留該狀態值供補打卡與管理者手動使用。
* **遲到判定讀取當下設定**：管理者改設定不會回溯重算歷史紀錄。這是刻意的 —— 回溯重算會改寫已核准的出勤資料，風險遠大於收益。須在設定頁以文字說明「僅影響後續打卡」。
* **時區工具的正確性是單點依賴**：所有模組共用 `getBusinessDate()`。好處是只有一處可能錯；壞處是錯了會全面錯。因此它在 `bootstrap-foundation` 就有獨立測試，本 change 再從打卡端點的角度覆蓋一次。
