## Context

`bootstrap-foundation` 已提供資料庫、`users` 資料表（含 `is_first_login`）、錯誤處理與前端骨架。本 change 在其上建立認證與授權層，是後續全部業務模組的共同前置。

`SPEC.md` §6.1 把「首次登入密碼修改」列為已知會卡死的坑，§7.1 與 §7.2 則是作品集能否被訪客順利體驗的關鍵。這三件事都集中在本 change。

## Goals / Non-Goals

**Goals:**

* 建立可被後續所有模組直接複用的 `authenticate` / `authorize` / 部門範圍 / 禁止自審四組授權原語。
* 讓首次登入改密碼流程在前後端都無法被繞過，也無法卡死。
* 讓訪客點開網站三秒內就能以任一角色進入系統。
* 讓 Render 冷啟動不會被誤認為「網站壞了」。

**Non-Goals:**

* 不實作使用者註冊（帳號一律由 `admin` 建立，屬 `demo-and-deploy`）。
* 不實作忘記密碼／密碼重設信流程（超出 `SPEC.md` 範圍）。
* 不實作 refresh token 輪替。
* 不實作任何業務端點（打卡、申請單、預約）。

## Decisions

### 決策 1：JWT 走 Bearer Token，不用 HTTP-only Cookie

**做法**：登入回傳 token 字串，前端存 `localStorage`，axios 攔截器統一附加 `Authorization` 標頭。

**為何不選 Cookie**：前端在 `*.vercel.app`、後端在 `*.onrender.com`，兩者是不同 site。Cookie 方案必須是第三方 Cookie，需 `SameSite=None; Secure` + `withCredentials` + CORS `credentials: true`。在 Safari ITP、Brave 與 Chrome 逐步收緊第三方 Cookie 的環境下，這代表**面試官用 Safari 打開作品集可能直接登不進去** —— 對一個以「無阻礙體驗」為目標的專案，這是不可接受的失敗模式。此外 `SameSite=None` 等於放棄 SameSite 的 CSRF 防護，還得再補一層 CSRF token，複雜度換來的是一個在真實環境會壞掉的方案。

**已知代價與緩解**：`localStorage` 可被 JS 讀取，站台若有 XSS 則 token 外洩。緩解方式是禁用 `dangerouslySetInnerHTML`、依賴 React 預設輸出轉義，並把此取捨寫進 README。這是有意識的取捨，不是疏忽。

### 決策 2：`is_first_login` 的唯一真實來源是資料庫，前端不快取推論

**做法**：登入回應與 `GET /api/auth/me` 皆從資料庫即時讀取 `is_first_login`；前端每次還原 session 都呼叫 `/me` 重新取得，不從 token payload 推斷。

**不這樣做會壞在哪**：若把 `is_first_login` 放進 JWT payload，改完密碼後舊 token 仍宣稱 `true`，使用者會被無限導回改密碼頁 —— 這正是 `SPEC.md` §6.1 描述的「更新卡死」。要修就得強制重新簽發 token 並替換，多一個容易漏掉的步驟。讓狀態只有一個來源，這個 bug 就不可能發生。

**代價**：每次還原 session 多一次 API 往返。對本專案的流量完全無感，且這次往返同時驗證了 token 是否仍有效，本來就該做。

### 決策 3：密碼與 `is_first_login` 在同一個 UPDATE 語句內更新

**做法**：
```sql
UPDATE users SET password_hash = $1, is_first_login = false, updated_at = now()
WHERE id = $2 RETURNING id, is_first_login;
```
並斷言 `rowCount === 1`。

**不這樣做會壞在哪**：拆成兩個 UPDATE 時，若第二句失敗（連線中斷、逾時），密碼已改但 `is_first_login` 仍為 `true`。使用者用新密碼登入 → 又被導回改密碼頁 → 輸入「舊密碼」時因為密碼已經改過而驗證失敗 → **永久卡死，且無法自救**。單一語句讓這個中間狀態在物理上不存在。

### 決策 4：登入失敗訊息統一，不區分「帳號不存在」與「密碼錯誤」

**做法**：兩種情況回傳完全相同的 401 與訊息。

**理由**：區分訊息等於提供帳號列舉（user enumeration）的側信道，攻擊者可用它盤點有效電子郵件。這是零成本就能避免的問題。

**已知代價**：使用者體驗略差（打錯 email 時不知道是哪裡錯）。以本專案有一鍵登入按鈕的前提，這個代價幾乎為零。

### 決策 5：冷啟動橫幅用「進行中請求計數器」，不用單一布林旗標

**做法**：axios 攔截器維護一個進行中請求的集合；request 攔截器為每個請求設 3 秒計時器，逾時則將其加入「緩慢請求集合」並顯示橫幅；response／error 攔截器移除該請求，集合清空時才隱藏橫幅。

**不這樣做會壞在哪**：若用單純的布林值，兩個並行的慢請求中先完成的那個會把橫幅關掉，而另一個仍在等待 —— 使用者看到橫幅閃一下就消失，畫面卻還是空的，比不顯示更困惑。計數器（或集合）確保橫幅生命週期涵蓋所有慢請求。

**實作細節**：計時器必須在 response 攔截器中清除，否則快速回應的請求仍會在 3 秒後誤觸橫幅。

### 決策 6：授權原語拆成四個獨立 middleware，而非一個大權限函式

**做法**：`authenticate`、`authorize(...roles)`、`assertSameDepartment(getTargetUserId)`、`assertNotSelfReview(getOwnerId)` 四者可自由組合。

**理由**：`requests-workflow` 有三種申請單、各有提交與審核端點，權限規則的組合方式略有不同。拆成正交的原語可以直接組合，不需為每個端點寫一份權限判斷；也讓每條規則能被獨立測試。

**為何不選另一個方案**：集中式的 policy 表（如 CASL）表達力更強，但對只有三種角色、六個模組的專案是過度設計，且會讓權限邏輯離端點定義更遠、更難閱讀。

**順序要求**：`authenticate` 必須永遠排在最前，否則未帶 token 的請求會得到 403 而非 401，語意錯誤且會誤導前端的自動登出邏輯。

## Risks / Trade-offs

* **`localStorage` 的 XSS 風險**：見決策 1。已接受並記錄於 README。
* **無 refresh token**：token 過期後使用者需重新登入。對作品集情境（`JWT_EXPIRES_IN` 設 8 小時）不構成問題，且避免了 refresh token 輪替與撤銷的複雜度。
* **每次還原 session 多一次 `/me` 請求**：在 Render 冷啟動時，這個請求本身可能觸發喚醒橫幅。這其實是好事 —— 訪客一進站就知道伺服器正在喚醒，而不是對著空白畫面猜。
* **密碼強度規則偏寬鬆**（8 碼、含英數）：刻意如此，作品集的訪客不該被密碼規則卡住。規則寫在後端 zod schema，前端顯示相同訊息，兩處必須一致否則使用者會收到矛盾提示。
