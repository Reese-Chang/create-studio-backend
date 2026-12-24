# Create Studio Backend (`create-studio-backend`)

Create Studio 官網自建後台之後端 API 服務，基於 Django 5.2 LTS + Django REST Framework + PostgreSQL 構建。

---

## 1. 架構特色與安全邊界

- **BFF 專用內部 API**：所有 `/api/*` 端點均由 `InternalTokenMiddleware` 保護，必須附帶 `X-Internal-Token` Header。
- **雙 Token 輪替機制**：支援多組逗號分隔的 Token，保證換 Key 過程零中斷。
- **無內建 Django Admin**：關閉 `/admin/` 站點，減少攻擊面與混淆。
- **統一錯誤格式**：一律回傳 `{ "error_code": "...", "message": "白話繁中", "fields": { ... } }`。
- **OpenAPI 3.0 自動生成**：透過 `drf-spectacular` 生成 `openapi.yaml`，供前端 RTK Query codegen 使用。

---

## 2. 環境需求

- Python 3.12 LTS
- [`uv`](https://github.com/astral-sh/uv) 套件管理工具（`brew install uv`）
- （可選）Docker & Docker Compose（用於本機 PostgreSQL 開發）

---

## 3. 快速上手（Quick Start）

### 本機直接執行（搭配 SQLite 開發）
```bash
# 1. 複製環境變數範例
cp .env.example .env

# 2. 安裝依賴與虛擬環境
uv sync

# 3. 執行資料庫遷移
uv run python manage.py migrate

# 4. 啟動開發伺服器（監聽 0.0.0.0:8000）
uv run python manage.py runserver 0.0.0.0:8000
```

### 本機 Docker Compose 執行（搭配 PostgreSQL 16）
```bash
docker compose up --build
```

---

## 4. 常用指令

| 動作 | 指令 |
| --- | --- |
| 啟動開發伺服器 | `make dev` 或 `uv run python manage.py runserver` |
| 執行資料庫遷移 | `make migrate` 或 `uv run python manage.py migrate` |
| 建立遷移檔 | `make makemigrations` |
| 執行單元測試 | `make test` 或 `uv run pytest` |
| 生成 OpenAPI 規格 | `make schema` 或 `uv run python manage.py spectacular --file openapi.yaml` |
| 資安漏洞掃描 | `make audit` 或 `uv run pip-audit` |

---

## 5. 環境變數清單（`.env`）

| 變數名稱 | 說明 | 範例 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Django 核心加密金鑰 | 生產環境必須設置強隨機字串 |
| `DJANGO_SETTINGS_MODULE` | 設定檔模組（dev 或 prod） | `config.settings.dev` |
| `ALLOWED_HOSTS` | 允許的主機名稱（逗號分隔） | `localhost,127.0.0.1,backend` |
| `DATABASE_URL` | 資料庫連線字串 | `postgres://user:pass@localhost:5432/dbname` |
| `INTERNAL_API_TOKENS` | BFF 與 Django 間內部通訊 Token（支援多組輪替） | `token1,token2` |
| `NEXT_REVALIDATE_URL` | Next.js on-demand revalidation URL | `http://localhost:3000/api/revalidate` |
| `REVALIDATE_SECRET` | Revalidation 呼叫共享密鑰 | `secret-string` |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare 帳戶 ID | 由負責人提供 |
| `CLOUDFLARE_IMAGES_API_TOKEN` | Cloudflare Images API Token（僅存放於後端） | 由負責人提供 |

---

## 6. 管理員帳號維護（Phase 2）

後續在 Phase 2 完成後，管理員帳號與密碼重設將透過 management command 執行：
```bash
# 建立管理員帳號（互動式輸入，不於終端紀錄明文密碼）
uv run python manage.py create_admin

# 重設管理員密碼
uv run python manage.py reset_admin_password
```
