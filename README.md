# Create Studio Backend：Workers + D1

新後端使用 TypeScript + Hono + Cloudflare Workers + D1。Next.js 頁面、BFF、Cookie 與 CSRF 流程沿用原設計。圖片仍放 R2 或 Cloudflare Images。

- [每個頁面、API 與後端 function 說明](docs/architecture.zh-TW.md)
- [前端頁面內的 function 對照](docs/frontend-functions.zh-TW.md)
- [本機操作、資料搬移與上線步驟](docs/deployment.zh-TW.md)
- [舊 Django 說明](docs/legacy-django.md)

## 本機啟動

需要 Node.js 22.12 以上。

此工作目錄已建立 `.dev.vars`，舊 SQLite 內容也已試搬至本機 D1。更換 `database_id` 後，Wrangler 的本機資料位置可能隨之改變；若出現 `no such table`，先依操作指南重新套用本機 migration，並將內容匯入新的空白本機庫。舊本機資料與原 SQLite 均保留。

```bash
npm ci
cp -n .dev.vars.example .dev.vars
npm run db:migrate:local
npm run admin -- create admin --local
npm run dev
```

若要保留原帳號與內容，請改走資料搬移流程，避免建立重複帳號。前端設定 BACKEND_INTERNAL_URL=http://localhost:8000，INTERNAL_API_TOKEN 與後端的某一組 INTERNAL_API_TOKENS 相同。

## 驗證

```bash
npm run typecheck
npm test
npm run build
```

測試在本機 workerd 執行真正 D1 SQL；build 只打包，不部署。

## 部署狀態

`wrangler.jsonc` 已填入測試站 D1 的實際 ID，雲端已套用全部 3 份 migration（含 `0003_service_category.sql`）並匯入既有 SQLite 內容與帳號。雲端金鑰使用 `wrangler secret put` 設定（`INTERNAL_API_TOKENS`、`NEXT_REVALIDATE_URL`、`REVALIDATE_SECRET`、`R2_ACCOUNT_ID`、`R2_ACCESS_KEY_ID`、`R2_SECRET_ACCESS_KEY`）；`.dev.vars` 僅供本機。

測試站 Worker 已發布至 `https://create-studio-backend-dev.create-studio.workers.dev`（每 5 分鐘執行排程維護），Worker 與 D1 名稱皆為 `create-studio-backend-dev`。正式站上線時將另行建立獨立 Worker、D1 與 Secrets。

舊 apps/、config/、Python 測試、Docker 檔案及 SQLite 保留供搬移與比對；新服務從 src/index.ts 啟動，不依賴 Python 或 PostgreSQL。
