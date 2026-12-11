# YCH & SY Arch. 建築作品探索與需求配對系統

目前版本將原型前端改為呼叫 FastAPI，並加入 SQLAlchemy/MySQL 相容資料模型、Cookie 認證、角色權限、資料匯入框架與測試。`data/demo.json` 仍是展示資料，**不會自動匯入資料庫，也不代表正式作品全集**。客戶 Python 原始檔完整保留於 `backend/original/`；新版 API 入口是 `backend/main.py`。

## 架構與目錄

```text
frontend/                 原生 HTML/CSS/JS 前端
backend/main.py           新 FastAPI 啟動入口
backend/app/              ORM、Schema、安全性與 API
backend/services/         配對規則
backend/original/         客戶 CLI 原始程式（保留）
backend/scripts/          管理員建立、正式資料匯入
backend/migrations/       Alembic migration
backend/tests/            API/權限/配對測試
data/demo.json            僅供前端展示；不是正式匯入資料
docs/nginx.conf.example   Nginx 反向代理範例
```

## 本機環境

需要 Python 3.11+、MySQL 8（或本機開發先用 SQLite）、Git 及 VS Code。Windows PowerShell：

```powershell
cd backend
py -3 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

設定 `backend/.env` 或 PowerShell 環境變數：

```powershell
$env:DATABASE_URL = "mysql+pymysql://ych_user:密碼@127.0.0.1:3306/ych_arch?charset=utf8mb4"
$env:JWT_SECRET = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
$env:COOKIE_SECURE = "false" # 本機 HTTP；正式 HTTPS 必須 true
$env:CORS_ORIGINS = "http://127.0.0.1:5500,http://localhost:5500"
```

此程式不會自動載入 `.env`；請由 VS Code launch 設定或終端載入環境變數。正式環境將 Secret 放在 AWS Secrets Manager，不提交 `.env`。建立 MySQL schema/user 後執行：

```powershell
cd backend
alembic upgrade head
python -m scripts.create_admin
uvicorn main:app --host 127.0.0.1 --port 8000
```

用 VS Code Live Server 開 `frontend/index.html`（預設 5500）。API 預設為同主機名稱的 8000 port，可設定 `window.YCH_API_BASE` 覆寫。API 文件：`http://127.0.0.1:8000/docs`。登入由後端 Argon2 驗證，JWT 存 HttpOnly Cookie；CSRF cookie + header 與 Origin 檢查保護寫入操作。正式部署需 HTTPS 並設 `COOKIE_SECURE=true`。

## 資料與權限

訪客作品 API 只回傳已公開資料；未公開作品回 404。員工 API 需 Staff/Admin Cookie，管理寫入 API 需 Admin。ORM 使用 SQLAlchemy 參數化查詢、外鍵、唯一作品編號及交易提交。作品需求補充保存在 `preferences` JSON 欄位（員工端可讀，公眾 Schema 不回傳）；內部資料在 `internal_data` 欄位只由員工 Schema 提供。進度另存關聯表並以 `is_public` 控制公開。

原始推薦規則已依 `backend/original/works_database.py` 移植：基地面積區間 +2、樓層相同 +2／差一層 +1、風格 +1、使用成員 +3、每項空間品質 +2；依分數高到低與作品編號排序，回傳前三筆。原始 `case_tools.py` 的天數估算仍保存在客戶 CLI 原始程式；正式 API 尚未完全移植該套估算，需以完整正式欄位映射後加入服務。

正式資料匯入工具目前要求 JSON 陣列，每筆至少 `work_code`、`title`，其他欄位依 ORM 命名；它會拒絕重複輸入及既有作品，只有明確加 `--allow-existing` 才允許更新。客戶正式 JSON 未提供，收到後先確認巢狀 schema、欄位語意與「未記錄／無」差異，再調整映射及驗證，不要直接拿 demo.json 匯入。

## 測試

```powershell
cd backend
pytest -q
```

測試強制使用獨立 SQLite 測試資料庫，不讀正式資料庫環境變數。涵蓋訪客公開資料隔離、推薦排序、未登入/員工/管理員權限、管理 CRUD、錯誤與停用帳號登入。

## 正式部署準備（尚未部署）

客戶需提供正式網域、AWS 帳號/權限、RDS MySQL 連線資訊、安全來源網域、正式 JSON 與正式初始管理員建立流程。建立 EC2、限制 RDS 僅允許 EC2 Security Group、Secrets Manager 儲存連線字串與 JWT Secret、部署程式並 `alembic upgrade head`，由 systemd 執行 Uvicorn 綁定 localhost；以 `docs/nginx.conf.example` 作為反向代理起點，接上 Route 53/客戶 DNS，再用 ACM（ALB）或 Certbot（EC2 Nginx）配置 HTTPS，並設 `COOKIE_SECURE=true`。部署前還需補上 Alembic 正式版本遷移審查、速率限制、備份排程、監控與恢復演練。

RDS 備份：啟用自動備份/point-in-time recovery，另定期加密快照。還原時建立新 RDS instance、限制網路存取、驗證資料，再切換 DATABASE_URL；不要直接覆寫唯一正式資料庫。Nginx 範例仍需依正式網域及 TLS 調整。AWS、網域和資料庫費用由客戶另付。

## 尚待完成

- 正式 JSON 尚無，資料欄位映射及正式匯入未完成。
- 未提供 MySQL/AWS/網域，因此未連線真實資料庫或部署。
- 原始 CLI 有工程進度分組、估算天數等進階邏輯；目前 ORM 已提供進度儲存與公開過濾，尚未將原始估算器轉成 API。
- 前端管理員 UI 目前提供作品 CRUD 與公開切換，使用者帳號及工程進度管理 API 已有基礎路由，管理介面仍需補齊。
