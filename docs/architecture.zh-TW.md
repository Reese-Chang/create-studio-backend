# 從零理解：每個頁面、API 與後端 function

## 我們改了什麼？

原本 Django 是要持續啟動的 Python 後端。現在新增一套 TypeScript 後端，Cloudflare 收到請求時執行。新服務從 `src/index.ts` 啟動，舊 Django 保留供資料搬移與比對。

| 名詞 | 白話解釋與用途 |
| --- | --- |
| Workers | Cloudflare 代為執行後端程式，處理讀取、修改與登入 |
| D1 | 使用 SQLite 的資料庫，保存文章、設定、帳號與登入紀錄 |
| API | 前端請後端做事的網址，例如取得作品或修改服務價格 |
| Hono | 把不同網址分配給正確 function 的路由工具 |
| Zod | 資料檢查工具，阻擋空白標題、錯誤分類與不合格式的圖片 |
| migration | 資料庫結構的版本紀錄，建立表格、索引與保護規則 |
| binding | Cloudflare 把資源交給程式的方式；`env.DB` 就是綁定的 D1 |
| secret | 不放在原始碼裡的祕密設定，例如內部金鑰 |
| Session | 可撤銷、會過期的登入狀態，讓管理員不用每次重填密碼 |
| BFF | Next.js 伺服器替瀏覽器轉送請求，隱藏內部金鑰與登入 token |
| 快取 | 暫時保存讀過的內容，儲存後通知 Next.js 更新 |

```mermaid
flowchart LR
  A[瀏覽器] --> B[Next.js 頁面與 BFF]
  B -->|內部金鑰；管理操作另附 Session| C[Workers API]
  C --> D[(D1：文字、設定、登入)]
  C -->|產生連結及驗證圖片| E[R2 或 Cloudflare Images]
  A -->|直接上傳圖片| E
  C -->|儲存後通知清除快取| B
```

`public` API 是提供前台內容，仍需由 Next.js 帶內部金鑰呼叫。圖片本身不存 D1，只存圖片 ID 或路徑。

## 每個頁面

畫面在旁邊的 `create-studio-frontend`，此專案只負責 API。本次保留既有畫面與 API 格式，改由 Workers 回應。頁面內 function 的說明見 `frontend-functions.zh-TW.md`。

| 網址 | 用途 | 對應 API 資源 |
| --- | --- | --- |
| `/` | 首頁：主視覺、輪播、服務、作品、評價、FAQ | public 的 hero-settings、banner-slides、services、works、reviews、faq |
| `/about` | 品牌文字及工作室圖片 | `/api/public/about` |
| `/services` | 服務、價格、介紹、多圖及預約連結 | `/api/public/services` |
| `/works` | 眉／眼／唇作品分類與圖片展示 | `/api/public/works` |
| `/reviews` | 顧客評價及成果照片 | `/api/public/reviews` |
| `/faq` | 常見問題與回答 | `/api/public/faq` |
| `/admin/login` | 輸入管理員帳密 | `POST /api/admin/auth/login` |
| `/admin` | 顯示帳號、管理入口、登出 | `GET /api/admin/auth/me`、`POST /api/admin/auth/logout` |
| `/admin/banner-slides` | 品牌主標／副標、輪播、順序、啟用狀態 | admin 的 hero-settings、banner-slides |
| `/admin/about` | 新增文字／圖片、編輯、上下架、排序 | `/api/admin/about` |
| `/admin/services` | 服務、價格、連結及多張圖片管理 | `/api/admin/services` |
| `/admin/works` | 作品、分類及多張圖片管理 | `/api/admin/works` |
| `/admin/reviews` | 評價圖片、備註及替代文字管理 | `/api/admin/reviews` |
| `/admin/faq` | 問題、回答、上下架與排序 | `/api/admin/faq` |
| 後端 `/health/` | 部署健康檢查 | 回傳 `{status: 'ok'}`，僅確認程式可回應 |
| 後端 `/schema/` | 下載原本 OpenAPI 規格 | 提供版本控制中的 `openapi.yaml` |
| 後端 `/schema/docs/` | 規格下載入口 | 原 Swagger 畫面改為簡單 HTML 說明頁 |

前台目前有靜態備援資料：部分清單為空或後端失敗時會顯示預設內容。因此全部下架不一定使畫面完全空白。這是既有前端行為，切換時要驗收。

## 按下儲存時的流程

以修改服務價格為例：

1. 管理頁送出表單至 Next.js。Next.js 檢查 CSRF，從 httpOnly Cookie 取得 Session。
2. Next.js 帶內部金鑰與 Session 轉送 Worker。
3. Worker 檢查金鑰、帳號啟用、登入到期與撤銷狀態。
4. Zod 驗證價格等欄位；本次有修改圖片時才驗證該圖片。
5. D1 在同一個 batch 內更新內容及新增快取通知工作，任一失敗整批回滾。
6. Worker 回傳新內容，用 `waitUntil` 在回應外繼續通知 Next.js 清除快取。
7. 通知失敗會保留工作，每五分鐘由排程再試。

內容儲存成功與前台快取更新是兩件事。通知未設定或故障時，內容仍會儲存，但前台可能暫時顯示舊資料。

## 每組內容都有的 API

`{resource}` 可填 `banner-slides`、`about`、`services`、`works`、`reviews`、`faq`。

| 方法與路徑 | 功能與結果 |
| --- | --- |
| `GET /api/public/{resource}` | 已上架內容陣列，依 sort_order、created_at、id 排序；移除後台狀態與時間 |
| `GET /api/admin/{resource}` | 全部內容陣列，包含上下架狀態 |
| `GET /api/admin/{resource}/{id}` | 讀取一筆供編輯 |
| `POST /api/admin/{resource}` | 新增，回傳 201 與新資料 |
| `PATCH /api/admin/{resource}/{id}` | 只修改送出的欄位，回傳更新後資料 |
| `DELETE /api/admin/{resource}/{id}` | 刪除，回傳 204 且沒有本文 |
| `POST /api/admin/{resource}/reorder` | 傳入 `{ids: [...]}`，依清單更新排序；不存在或重複 ID 會失敗 |

排序允許部分清單，與原後端相同；未傳入的項目不變。前端應提交完整清單，避免順序重複。

服務 API 同時接受結尾有或沒有 `/` 的路徑。服務的 `category` 只接受英文代碼 `powder-brows`（霧眉）或 `hairline`（髮際線），新增省略時預設 `powder-brows`；PATCH 省略時保留原值。後台及前台回應均包含此欄位。`0003_service_category.sql` 會將既有服務回填為 `powder-brows`，部署新版 Worker 前需先套用 migration。

## 資料表

| 表格 | 內容 |
| --- | --- |
| banner_slides／hero_settings | 輪播，以及唯一一筆品牌文案（id 固定 1） |
| about_items | 關於我們的文字／圖片項目 |
| service_items | 服務、分類代碼、價格字串、連結、圖片陣列 |
| work_items | 作品、分類、圖片陣列 |
| review_items／faq_items | 評價圖片，以及問題與回答 |
| admin_users | 帳號、密碼雜湊、啟用狀態、最後登入時間 |
| admin_sessions | token 的 SHA-256、帳號關聯、期限與撤銷時間 |
| login_attempts | 失敗次數與鎖定期限，跨 Worker 共用 |
| revalidation_jobs | 待送的 Next.js 快取通知與嘗試次數 |
| reorder_checks | 排序交易中的存在性檢查，成功後清空 |

UUID 是資料的唯一識別碼；布林在 D1 存 0／1，回傳轉回 true／false；圖片陣列存 JSON 文字，回傳轉回陣列。日期統一 UTC ISO，畫面再轉成需要的時區。

輪播規則由資料庫 trigger 保護：最多六張啟用圖，最後一張不能停用或刪除，即使同時送出請求也會檢查。新空資料庫可為零張，需先新增第一張。

## 每個後端 function

以下涵蓋這次新增服務的全部具名 function、middleware 與入口回呼。六組內容共用 CRUD，差異集中在欄位設定，不複製六份相同程式。

### `src/index.ts`

| function／回呼 | 用途 |
| --- | --- |
| fetch（app.fetch） | HTTP 入口，找到路由、跑驗證、呼叫對應處理 function |
| scheduled | 收到每五分鐘排程，交給 scheduledMaintenance |
| app.use('*', …) | 回應加入 no-store、nosniff、禁止 iframe 嵌入的標頭 |
| app.onError | 將錯誤交給 errorResponse |
| app.notFound | 未知路徑回傳統一 404 |
| health 回呼 | 回傳 status: ok，不查外部服務 |
| schema 回呼 | 回傳原 OpenAPI YAML |
| schema/docs 回呼 | 回傳簡單規格入口頁 |
| upload-url 回呼 | 驗證身分後呼叫 generateUploadUrl |
| 內容路由回呼 | 從網址取得 resource、id，轉交下列共用內容 function |

### `src/security.ts`

| function | 輸入 → 輸出／副作用 |
| --- | --- |
| secureEqual | 兩字串 → 先做固定長度 SHA-256，再以固定時間比較 |
| sha256 | 字串 → 十六進位 SHA-256，用於 token 與限流 key |
| verifyPassword | 密碼與 Django PBKDF2-SHA256 雜湊 → 是否吻合，不存明文 |
| internalAuth | X-Internal-Token → 與可輪替金鑰清單比對，不符回 401 |
| adminAuth | Bearer token → 查雜湊、帳號狀態、七天期限與兩小時閒置期限；成功更新最後使用時間並提供目前帳號 |

保留每次管理 API 更新閒置時間的原規則。密碼保留原 Django 的 PBKDF2 運算量，正式登入 CPU 成本需實測，不能假設免費額度足夠。

### `src/auth.ts`

| function | 用途 |
| --- | --- |
| login | 驗證帳密，先原子保留嘗試次數，檢查 D1 限流；成功建立七天 Session，回傳 token 與 expires_at |
| logout | 為目前 Session 寫入 revoked_at，使 token 立即失效 |
| me | 回傳 id、username、email、last_login，移除內部 session_id |

同帳號與可信 BFF 提供的 IP 五次失敗後鎖十五分鐘。不存在的帳號也執行預設工作量的密碼計算。大量並行請求會保守占用嘗試次數。

### `src/validation.ts`

| function／規則 | 用途 |
| --- | --- |
| text | 建立字串檢查：去除首尾空白，可限制長度 |
| resources | 固定資源名稱 → 固定表名與欄位規則；六組內容差異集中在這裡 |
| heroSchema／loginSchema | 檢查首頁文案與帳密；密碼保留原始空白 |
| reorderSchema | UUID 清單至少一筆、最多 1000 筆且不能重複 |
| validate | 原始資料與規則 → 去除未知欄位的合法資料，否則拋欄位錯誤 |
| readJson | 逐段讀取 Request，實際大小最多 1 MB；格式錯誤、類型錯誤與超量有明確回應 |

### `src/content.ts`

| function | 用途 |
| --- | --- |
| resource | 從固定白名單取得表名與規則，防止任意表名進 SQL |
| serialize | 將 D1 JSON 文字、0／1 還原；public 模式移除後台欄位 |
| findItem | 依固定表名與 ID 查一筆，不存在回 404 |
| listContent | 列出全部或已上架內容，依順序回傳 |
| getContent | 回傳單筆內容給編輯頁 |
| validateContentImages | 檢查關於我們的文字／圖片必填條件，並驗證本次改動圖片 |
| sqlValue | 將 JS 布林、陣列等轉成可綁定的 SQLite 值 |
| saveContent | 新增或 PATCH；驗證後只寫入可修改欄位，與通知工作一同提交，回傳新資料 |
| deleteContent | 刪除、排入通知，回傳無本文的 204 |
| reorderContent | 同一 batch 驗證每個 ID 並寫排序；任一不存在就整批回滾 |
| getHero | 取得唯一一筆首頁品牌主標、副標及更新時間 |
| updateHero | 部分修改文案，保留沒傳的值，排入首頁快取通知 |

PATCH 不接受修改 ID、created_at；未知欄位會忽略。排序不另改 updated_at，與舊系統一致。所有使用者值都使用 SQL 參數綁定。

### `src/images.ts`

| function | 用途 |
| --- | --- |
| storageMode | 檢查 R2／Images 設定；mock 僅限非正式環境，缺設定時回 502 |
| r2Client | 以 Worker secrets 建立 AWS Signature V4 簽章工具 |
| r2Url | 固定帳戶、bucket 與圖片 ID → R2 API 網址，不接受任意主機 |
| imagesRequest | 向固定 Cloudflare Images API 發出帶金鑰與逾時的請求 |
| generateUploadUrl | 產生有效 30 分鐘的 R2 PUT 簽章網址，或 Images POST 網址；回傳 upload_url、image_id |
| verifyImage | R2 HEAD 確認存在，或 Images 確認上傳完成；找不到回 400，服務故障回 502 |

既有 http(s) 圖片網址與單斜線本機路徑可直接保存，後端不抓取這些網址。正式模式不會因 demo／mock 字首就跳過檢查。R2 簽章網址在到期前可重複使用，並非一次性票券。

### `src/revalidation.ts`

| function | 用途 |
| --- | --- |
| revalidationJob | 建立尚未執行的 INSERT statement，讓內容更新與通知工作一起 batch |
| flushRevalidation | 取最舊 25 筆工作、合併 tags、通知 Next.js；成功刪除，失敗記錄 attempts 並保留重試 |
| scheduledMaintenance | 補送通知，清除過期限流與到期／撤銷 Session |

通知可重複，清除同一快取多次安全。未設定網址或祕密時暫不傳送，工作會保留；持續累積時需檢查設定及服務。

### `src/errors.ts` 與型別

| function／型別 | 用途 |
| --- | --- |
| ApiError.constructor | 保存 HTTP 狀態、錯誤代碼、白話訊息、欄位提示及選填等待時間 |
| errorResponse | 已知錯誤與輪播 trigger → 統一 JSON；未知錯誤回一般 500，不洩漏 SQL 或金鑰 |
| Env／AdminIdentity／AppEnv／Row | 描述設定、登入者與資料列的 TypeScript 型別，不會執行 |
| assets.d.ts | 告知 TypeScript YAML 匯入是文字，沒有執行 function |

## 每個工具 function

| 位置／function | 用途 |
| --- | --- |
| scripts/admin.mjs → promptSecret | 終端機讀密碼、不回顯、不把密碼放命令列 |
| promptSecret → onData | 接收字元、處理 Enter、退格、Ctrl-C |
| promptSecret → finish | 還原終端機狀態、移除監聽、完成或取消輸入 |
| hashPassword | 隨機 salt 與 100 萬次 PBKDF2-SHA256，產生 Django 相容格式 |
| quote | 跳脫 SQL 字串中的單引號 |
| main | 檢查 create／reset 參數、讀密碼、檢查帳號、產生權限 0600 的暫存 SQL、執行 Wrangler，最後清掉暫存檔；reset 撤銷舊 Session |
| scripts/export_sqlite.py → quote | 將 NULL、數字、字串轉 SQL 常值 |
| timestamp | Django 日期 → UTC ISO |
| insert | 一筆固定表格資料 → INSERT SQL |
| export | 唯讀開啟舊 SQLite、還原標準 UUID、匯出內容及帳號雜湊與文案；不搬移 Session |

## 測試 function

`worker-tests/api.test.ts` 中的 `request` 建立測試 HTTP 請求；`newSession` 直接建立測試 Session，避免 CRUD 重複做昂貴密碼運算；`beforeAll` 打包、啟動本機 workerd、套用 SQL、建立測試帳號；`afterAll` 關閉執行環境並清理暫存檔。每個 `it` 回呼驗證一個可觀察行為，測試資料不會寫入雲端 D1。

`worker-tests/services.test.ts` 的 `createWorker` 建立具有真實 D1 的測試 Worker，僅替換外部圖片／Next.js 網路；`api` 發送帶測試 Session 的 POST；`recover` 讓假外部服務從故障轉為成功，驗證排程重試。其 `beforeAll` 打包程式，`afterAll` 關閉各測試 Worker。測試涵蓋正式模式拒絕 mock、R2 簽章與 HEAD、Images 格式、圖片服務失敗不寫入、通知失敗後成功重試。
