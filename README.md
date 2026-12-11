# YCH & SY Arch. 建築作品探索與需求配對系統

目前版本將原型前端改為呼叫 FastAPI，並加入 SQLAlchemy/MySQL 相容資料模型、Cookie 認證、角色權限、資料匯入框架與測試。`data/demo.json` 仍是展示資料，**不會自動匯入資料庫，也不代表正式作品全集**。客戶 Python 原始檔完整保留於 `backend/original/`；新版 API 入口是 `backend/main.py`。

## 架構與目錄

```text
frontend/                 原生 HTML/CSS/JS 前端
backend/main.py           新 FastAPI 啟動入口
backend/app/              設定、ORM、Schema、安全性、API 與配對服務
backend/original/         客戶 CLI 原始程式（保留）
backend/scripts/          管理員建立、正式資料匯入
backend/migrations/       Alembic migration
backend/tests/            API/權限/配對測試
data/demo.json            僅供前端展示；不是正式匯入資料
docs/nginx.conf.example   Nginx 反向代理範例
```

## 本機環境

需要 Python 3.11+、MySQL 8、Git 及 VS Code。MySQL SSH tunnel 預設連線到 `127.0.0.1:3307`。Windows PowerShell：

```powershell
cd backend
py -3 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

所有可調整的連線端點與執行設定集中在 `backend/.env`，從 `.env.example` 複製後修改：

修改 `MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_DATABASE`、`MYSQL_USER`、`MYSQL_PASSWORD` 設定資料庫；目前 tunnel port 預設為 `3307`。`S3_PUBLIC_URL_TEMPLATE` 可調整 S3 圖片網址格式，預設使用 `https://{bucket}.s3.amazonaws.com/{key}`。`API_HOST`、`API_PORT`、`CORS_ORIGINS` 可調整 API 綁定位址、port 和前端來源。`AUTO_MIGRATE=true` 時，API 啟動會先執行 `alembic upgrade head`，失敗就停止啟動。請將 `JWT_SECRET` 換成至少 32 字元的隨機值；正式環境的 Secret 放在 AWS Secrets Manager，不提交 `.env`。先建立 MySQL schema/user 後啟動：

```powershell
cd backend
python main.py
```

`python main.py` 會自動載入 `backend/.env`，先確認/升級資料表再依 `API_HOST` / `API_PORT` 啟動。第一次啟動後，可在另一個 backend 終端執行 `python -m scripts.create_admin` 建立管理員。用 VS Code Live Server 開 `frontend/index.html`（預設 5500）。API 文件預設為 `http://127.0.0.1:8000/docs`；若前端和 API 不同主機或 port，可在載入前端 `main.js` 前設定 `window.YCH_API_BASE = "http://主機:port/api"`。登入由後端 Argon2 驗證，JWT 存 HttpOnly Cookie；CSRF cookie + header 與 Origin 檢查保護寫入操作。正式部署需 HTTPS 並設 `COOKIE_SECURE=true`。

啟動時執行的是 Alembic 已登記的 migration，不是自動比對任意資料庫欄位；新增或修改欄位時仍需新增 migration revision。MySQL 資料庫本身需先建立，應用程式帳號需有建立/修改資料表的權限。

## 資料與權限

訪客作品 API 只回傳已公開資料；未公開作品回 404。員工 API 需 Staff/Admin Cookie，管理寫入 API 需 Admin。ORM 使用 SQLAlchemy 參數化查詢、外鍵、唯一作品編號及交易提交。作品需求補充保存在 `preferences` JSON 欄位（員工端可讀，公眾 Schema 不回傳）；內部資料在 `internal_data` 欄位只由員工 Schema 提供。進度另存關聯表並以 `is_public` 控制公開。

### 既有 MySQL 作品與圖片

若 MySQL 使用既有的 `works`（`work_id`、`display_name`、`work_details` 等欄位）及 `work_images` 表，公開作品 API 會直接讀取既有資料。啟用 `AUTO_MIGRATE=true` 後，revision `0003_legacy_catalog_workspaces` 會保留並映射既有作品資料、封面網址及作品編號，補上應用程式欄位，並建立作品進度與審核表，讓員工工作區、管理工作區及新增作品流程可使用 ORM；`0004_legacy_workspace_insert_compat` 讓舊欄位可供新 ORM 作品寫入。遷移會將 `works` 主鍵改為新增的數字 `id`，原 `work_id` 保留為唯一欄位，並在 `work_images` 加入數字關聯。**首次執行前務必先備份資料庫，並先在 debug 副本驗證**。S3 圖片網址依 `S3_PUBLIC_URL_TEMPLATE` 組成；物件須可供網站讀取。

原始推薦規則已依 `backend/original/works_database.py` 移植：基地面積區間 +2、樓層相同 +2／差一層 +1、風格 +1、使用成員 +3、每項空間品質 +2；依分數高到低與作品編號排序，回傳前三筆。原始 `case_tools.py` 的天數估算仍保存在客戶 CLI 原始程式；正式 API 尚未完全移植該套估算，需以完整正式欄位映射後加入服務。

正式資料匯入工具目前要求 JSON 陣列，每筆至少 `work_code`、`title`，其他欄位依 ORM 命名；它會拒絕重複輸入及既有作品，只有明確加 `--allow-existing` 才允許更新。客戶正式 JSON 未提供，收到後先確認巢狀 schema、欄位語意與「未記錄／無」差異，再調整映射及驗證，不要直接拿 demo.json 匯入。

## 測試

```powershell
cd backend
pytest -q
```

測試使用獨立 SQLite 測試資料庫，不連接 `.env` 設定的 MySQL。正式/本機服務資料庫一律由 `.env` 設定 MySQL。涵蓋訪客公開資料隔離、推薦排序、未登入/員工/管理員權限、管理 CRUD、錯誤與停用帳號登入。

## 正式部署準備（尚未部署）

客戶需提供正式網域、AWS 帳號/權限、RDS MySQL 連線資訊、安全來源網域、正式 JSON 與正式初始管理員建立流程。web1、web2 必須連到同一個 MySQL 資料庫；若使用 SSH tunnel，兩台 EC2 各自都要建立指向該資料庫的 tunnel，`127.0.0.1:3307` 只代表各自 EC2 上的本機端點。兩台啟動時會用 MySQL `GET_LOCK` 序列化 migration，等待鎖最多 300 秒；migration 失敗時該台不會啟動。這避免同時改 schema，但不會自動保證新舊程式版本相容，migration 仍需採向後相容的增量變更。再由 systemd 執行 Uvicorn 綁定 localhost；以 `docs/nginx.conf.example` 作為反向代理起點，接上 Route 53/客戶 DNS，再用 ACM（ALB）或 Certbot（EC2 Nginx）配置 HTTPS，並設 `COOKIE_SECURE=true`。`AUTO_MIGRATE=false` 可停用啟動遷移（例如改用獨立部署步驟）。部署前還需補上 Alembic 正式版本遷移審查、速率限制、備份排程、監控與恢復演練。

RDS 備份：啟用自動備份/point-in-time recovery，另定期加密快照。還原時建立新 RDS instance、限制網路存取、驗證資料，再切換 `.env` 的 MySQL 連線設定；不要直接覆寫唯一正式資料庫。Nginx 範例仍需依正式網域及 TLS 調整。AWS、網域和資料庫費用由客戶另付。

## 尚待完成

- 正式 JSON 尚無，資料欄位映射及正式匯入未完成。
- 本機作品 API 已透過 MySQL SSH tunnel 驗證讀取既有公開作品與封面；正式 AWS/網域部署仍未完成。
- 原始 CLI 有工程進度分組、估算天數等進階邏輯；目前 ORM 已提供進度儲存與公開過濾，尚未將原始估算器轉成 API。
- 前端管理員 UI 目前提供作品 CRUD 與公開切換，使用者帳號及工程進度管理 API 已有基礎路由，管理介面仍需補齊。
