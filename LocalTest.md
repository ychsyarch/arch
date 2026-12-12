# 本機測試

## 1. 準備

先啟動 MySQL SSH tunnel，確認 `127.0.0.1:3307` 可連到資料庫。PowerShell：

```powershell
cd D:\note\github\arch\backend
if (-not (Test-Path .venv)) { py -3.10 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

確認 `.env` 的 MySQL 主機、連接埠、資料庫及帳密正確。要測試管理工作區、作品工作區及新增作品，請設 `AUTO_MIGRATE=true`，讓啟動時套用升級；首次執行前先備份 debug 資料庫。只讀測試既有作品時才設 `AUTO_MIGRATE=false`。不要分享或提交 `.env`。

## 2. 建立登入帳號

帳號會建立在 `.env` 指向的 MySQL，先確認資料庫位置正確。第一次使用空資料庫時，先將 `AUTO_MIGRATE=true` 並啟動一次 Backend，等 migration 成功後，在另一個 PowerShell 視窗執行：

```powershell
cd D:\note\github\arch\backend
.\.venv\Scripts\python.exe -m scripts.create_admin
```

依提示輸入管理員帳號、Email 和至少 12 個字元的密碼；密碼不會顯示。這個指令只建立 `admin`，而且只需執行一次。之後用管理員登入，在後台「使用者管理」建立 `staff` 員工或其他 `admin` 管理員帳號。系統沒有公開的自行註冊功能。

若 `.env` 指向共用或正式 MySQL，建立的帳號也會進入該資料庫；本機測試請先確認連線目標。

## 3. 啟動服務

終端機一（Backend）：

```powershell
cd D:\note\github\arch\backend
.\venv\Scripts\python.exe main.py
```

終端機二（Frontend）：

```powershell
python -m http.server 5500 
cd D:\note\github\arch\frontend
py -3.10 -m http.server 5500 --bind 127.0.0.1
```

瀏覽 `http://127.0.0.1:5500/index.html`。API 健康檢查：`http://127.0.0.1:8000/api/health`；作品資料：`http://127.0.0.1:8000/api/works`。圖片需能由瀏覽器公開讀取 S3 物件。

停止服務：各終端機按 `Ctrl+C`。

## 4. 執行測試

```powershell
cd D:\note\github\arch\backend
.\.venv\Scripts\python.exe -m pytest -q
cd ..
node --test frontend\tests\*.test.js
```