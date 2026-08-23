# 對 Neon.tech 執行 Migration 與 Seed

本專案的 migration／seed 腳本（`db/scripts/migrate.js`、`db/scripts/seed.js`）以連線字串是否指向
`localhost` / `127.0.0.1` / Docker 服務名稱 `postgres` 判斷是否為本機資料庫，非本機一律自動啟用
`ssl: { rejectUnauthorized: false }`（見 `backend/src/config/db.js`、`db/scripts/migrate.js` 的
`resolveSsl()`），因此對 Neon 執行時**不需要額外設定**，只要 `DATABASE_URL` 指向 Neon 即可。

## 1. 建立 Neon 專案與連線字串

1. 於 [Neon Console](https://console.neon.tech) 建立專案與資料庫。
2. 取得連線字串，格式如下（**含 `?sslmode=require`**）：

   ```
   postgresql://<user>:<password>@<host>.neon.tech/<database>?sslmode=require
   ```

3. 將此字串設為環境變數 `DATABASE_URL`（本機測試時寫入根目錄 `.env`；正式環境則於
   Render 的環境變數設定）。

## 2. 執行 migration 與 seed

```bash
# 於專案根目錄，確認 .env 的 DATABASE_URL 已指向 Neon
npm run db:migrate
npm run db:seed
```

兩個指令與本機 Docker 資料庫共用完全相同的腳本（見 design 決策 4：CI 與本機共用同一套
migration／seed helper），差異僅在於連線字串指向 Neon、且 SSL 由 `resolveSsl()` 自動偵測啟用。

## 3. SSL 注意事項

- `db.js` 與 `db/scripts/*.js` 的 `resolveSsl()` 皆以 `/localhost|127\.0\.0\.1|@postgres[:/]/`
  判斷是否為本機資料庫；只要 `DATABASE_URL` 的主機名稱包含 `neon.tech`，即會落入「非本機」分支，
  自動帶上 `ssl: { rejectUnauthorized: false }`。
- Neon 要求連線加密，若連線字串遺漏 `?sslmode=require`，部分用戶端仍可能因平台差異連線失敗；
  建議連線字串**明確附上** `?sslmode=require`，與自動偵測的 `ssl` 設定雙重保險。
- `001_init.sql` 開頭的 `CREATE EXTENSION IF NOT EXISTS btree_gist;` 需要資料庫使用者具備
  建立延伸模組的權限。Neon 的預設角色具備此權限，`btree_gist` 可正常啟用（供 `room_bookings`
  的排除約束使用，見 design 決策 3）。

## 4. 驗證

執行 migration 後，可用以下指令快速確認資料表與延伸模組皆已就緒：

```sql
SELECT extname FROM pg_extension WHERE extname = 'btree_gist';
SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';
```

再執行 `npm run db:seed`，並以展示帳號（見根目錄 README「展示帳號」章節）登入前端確認可正常使用。
