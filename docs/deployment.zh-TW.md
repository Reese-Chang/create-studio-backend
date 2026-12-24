# 本機操作、資料搬移與正式上線

## 1. 本機建立

在後端目錄執行，需要 Node.js 22.12 以上：

```bash
npm ci
cp -n .dev.vars.example .dev.vars
npm run db:migrate:local
```

這會安裝鎖定版本套件、建立本機設定及本機 D1；不會建立雲端服務。若是全新資料，可建立管理員：

```bash
npm run admin -- create admin --local
npm run dev
```

密碼依提示輸入至少 12 字元，不會回顯。Worker 在 `http://localhost:8000` 啟動；若 Django 還占用該 port，先在原終端機停止它。若要保留舊資料與帳號，先走下一節，避免建立重複帳號。

前端伺服器的環境設定：

```dotenv
BACKEND_INTERNAL_URL=http://localhost:8000
INTERNAL_API_TOKEN=local-internal-token-change-me
REVALIDATE_SECRET=replace-with-same-secret-as-nextjs
```

內部金鑰需對應後端某一組 `INTERNAL_API_TOKENS`；快取祕密需一致。設定變更後重新啟動 Next.js。這次不改前端原始碼，沿用它的 BFF、Cookie、CSRF 與上傳邏輯。

`.dev.vars` 的 `IMAGE_STORAGE=mock` 只能模擬取得上傳網址，無法真的上傳圖片。完整上傳驗證需設定真實 R2／Images。

## 2. 搬移原 SQLite 資料

先備份並確認 `db.sqlite3` 是正確資料來源；停止舊後台寫入，再匯出。工具僅支援 SQLite；若正式資料在 PostgreSQL，需要另外從該來源匯出。

```bash
python3 scripts/export_sqlite.py --source db.sqlite3 --output data-export/legacy.sql
npx wrangler d1 execute DB --local --file data-export/legacy.sql
```

目標應是「已套用 migration，但尚未建立內容或帳號」的新資料庫。工具保留 UUID、內容、圖片 ID、排序、上下架、建立／更新時間與帳號密碼雜湊；文案會更新預設值。Session 不搬移，切換後重新登入。

匯出採唯讀開啟原資料庫、日期轉 UTC ISO、UUID 還原標準連字號格式。輸出權限為 0600，不覆蓋同名檔；請為下一次匯出使用不同檔名。`data-export/` 已忽略提交，檔案含密碼雜湊，不應公開。非 PBKDF2-SHA256 或迭代次數超過 100,000 的帳號，匯入後必須使用下方管理工具重設密碼；不要手動改雜湊中的次數。

Wrangler 匯入可能分段執行，不能假設整份檔案可一起回滾。失敗時先查看錯誤，再使用新的空白目標庫重跑；不要忽略重複 ID／帳號錯誤，也不要刪除原始資料庫。demo／mock 圖片會保留，正式使用前應換真實圖片。

## 3. 建立 Cloudflare D1

本機驗證後，用自己的帳號執行：

```bash
npx wrangler login
npx wrangler d1 create create-studio-backend-dev
```

登入會透過瀏覽器授權。將建立後回傳的 `database_id` 填入 `wrangler.jsonc`，取代全為 0 的占位值；binding 保持 `DB`。

目前預設部署目標是測試站：Worker 與 D1 名稱皆為 `create-studio-backend-dev`。`ENVIRONMENT=production` 表示雲端執行時禁止假圖片模式，並非正式站的名稱。日後正式站須使用獨立 Worker、D1 與設定。

若錯誤網址出現 `/accounts/dummy-cf-account/`，表示 Wrangler 讀到了舊 Django 範例設定。檢查 `.env`、`.dev.vars` 與終端機環境，不要保留假的 `CLOUDFLARE_ACCOUNT_ID`；已登入的 Wrangler 可從授權帳號選擇實際帳戶。此名稱同時也是 Wrangler 的系統環境變數，不只是 Images 的設定。

```bash
npm run db:migrate:remote
```

要搬移舊資料時，在新的雲端 D1 匯入驗證過的檔案：

```bash
npx wrangler d1 execute DB --remote --file data-export/legacy.sql
```

若不搬移資料，建立全新正式管理員：

```bash
npm run admin -- create admin --remote
```

`--local` 是電腦上的資料，`--remote` 是 Cloudflare 綁定的雲端資料。測試與正式雲端應各有獨立 D1、Worker 名稱及 Wrangler 設定；目前沒有預設 staging 綁定。

## 4. 設定正式金鑰

```bash
npx wrangler secret put INTERNAL_API_TOKENS
npx wrangler secret put NEXT_REVALIDATE_URL
npx wrangler secret put REVALIDATE_SECRET
```

依序輸入隨機內部金鑰、正式前端 `https://你的網站/api/revalidate`、與前端一致的快取祕密。前端 `INTERNAL_API_TOKEN` 對應後端其中一組即可；後端可用逗號分隔多組支援輪替。

`.dev.vars` 僅供本機。正式金鑰不寫在原始碼，不使用 `NEXT_PUBLIC_` 前綴。

## 5. 選擇圖片服務

### R2

保持 `IMAGE_STORAGE: "r2"`，把 `R2_BUCKET_NAME` 設為既有 bucket，並設定：

```bash
npx wrangler secret put R2_ACCOUNT_ID
npx wrangler secret put R2_ACCESS_KEY_ID
npx wrangler secret put R2_SECRET_ACCESS_KEY
```

憑證需能讀取物件資訊及寫入物件。前端的圖片公開網域設定沿用原本配置；Worker 使用的 S3 API 網址是上傳／驗證用途，兩者不同。

R2 bucket 需設定 CORS，允許前端直接 PUT。可在 Dashboard 使用類似規則，替換網域：

```json
[
  {
    "AllowedOrigins": ["https://你的網站", "http://localhost:3000"],
    "AllowedMethods": ["PUT"],
    "AllowedHeaders": ["Content-Type"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3600
  }
]
```

正式環境只保留必要來源。簽章網址有效 30 分鐘，到期前可重複 PUT。這次保留原上傳能力，沒有增加刪圖、轉檔或掃描功能。

### Cloudflare Images

將 `IMAGE_STORAGE` 改成 `images`，並設定：

```bash
npx wrangler secret put CLOUDFLARE_ACCOUNT_ID
npx wrangler secret put CLOUDFLARE_IMAGES_API_TOKEN
```

Token 需有 Images 讀寫權限。前端沿用 Images delivery 設定。正式模式缺少設定會回 502，不會自動使用假圖片模式。

## 6. 驗證與發布

```bash
npm run typecheck
npm test
npm run build
npm run deploy
```

前三個依序檢查型別、API 行為及打包；只有最後一個發布。取得 Worker HTTPS 網址後，把前端正式 `BACKEND_INTERNAL_URL` 改成該網址，確認兩邊金鑰一致，再重新部署前端。前端不必也搬到 Cloudflare。

密碼政策集中在 `src/password-policy.json`，新建、重設與模擬驗證使用 100,000 次 PBKDF2-SHA256；驗證依雜湊內的次數執行，超過平台上限則記錄重設提示、執行模擬驗證並回覆一般帳密錯誤。此設定為配合 Workers 上限的取捨，低於 OWASP 建議的 600,000 次。登入仍消耗 CPU，正式上線應實測並配置合適方案及 CPU 額度，不要假設免費方案可承受。[官方 CPU 限制](https://developers.cloudflare.com/workers/platform/limits/)

## 7. 逐頁驗收

1. `/health/`、`/schema/` 正常回應。
2. 管理員可登入、重新整理保持登入、登出後管理操作失敗。
3. 首頁主標、副標與輪播更新後，前台取得新內容。
4. 關於我們驗證文字／圖片；服務驗證價格、連結與多圖。
5. 作品驗證分類與多圖；評價驗證圖片及替代文字。
6. FAQ 驗證問題／回答；各管理頁驗證排序及上下架。
7. 真正上傳圖片、儲存、重新登入後確認仍可顯示。
8. `revalidation_jobs` 正常清空或短暫保留；持續累積時檢查網址、金鑰與 Workers 日誌。

本機測試不涵蓋真實帳戶權限、R2 CORS、公開圖片網域或正式 Next.js 部署，需在設定後完成這些驗收。

本機 `wrangler dev` 不會自動觸發每五分鐘排程。要手動測試排程，可在 Worker 啟動後呼叫 `http://localhost:8000/cdn-cgi/local/scheduled`；正式部署由 Cloudflare 自動排程。

## 8. 維護與切回

重設正式管理員密碼，並撤銷舊登入：

```bash
npm run admin -- reset admin --remote
```

舊帳號若使用超過 100,000 次的 PBKDF2，部署新版本後也必須執行上述重設指令才能登入。將 `admin` 替換成實際帳號，依互動提示輸入密碼兩次（可以沿用原密碼），工具會產生新 salt 與新雜湊並撤銷舊 Session；不用將密碼貼到聊天或命令列。若剛才的失敗嘗試已觸發限流，請依回應等待鎖定到期再重試。

查看待送通知：

```bash
npx wrangler d1 execute DB --remote --command "SELECT count(*) AS pending FROM revalidation_jobs"
```

發布前匯出 D1 備份：

```bash
npx wrangler d1 export DB --remote --output data-export/d1-before-release.sql
```

切換期間保留原 Django 與資料。前端後端網址可以暫時改回舊服務，但 D1 新增內容不會自動回寫舊庫；需先處理切換後資料，避免資料分岔。

官方參考：[migrations](https://developers.cloudflare.com/d1/reference/migrations/)、[secrets](https://developers.cloudflare.com/workers/configuration/secrets/)、[R2 CORS](https://developers.cloudflare.com/r2/buckets/cors/)。
