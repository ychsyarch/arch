# 本機測試

## 1. 準備

先啟動 MySQL SSH tunnel，確認 `127.0.0.1:3307` 可連到資料庫。PowerShell：

```powershell
cd D:\note\github\arch\backend
if (-not (Test-Path .venv)) { py -3.10 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

確認 `.env` 的 MySQL 主機、連接埠、資料庫及帳密正確。只測試既有作品資料時設 `AUTO_MIGRATE=false`，避免啟動時修改資料庫；不要分享或提交 `.env`。

## 2. 啟動服務

終端機一（Backend）：

```powershell
cd D:\note\github\arch\backend
.\.venv\Scripts\python.exe main.py
```

終端機二（Frontend）：

```powershell
cd D:\note\github\arch\frontend
py -3.10 -m http.server 5500 --bind 127.0.0.1
```

瀏覽 `http://127.0.0.1:5500/index.html`。API 健康檢查：`http://127.0.0.1:8000/api/health`；作品資料：`http://127.0.0.1:8000/api/works`。圖片需能由瀏覽器公開讀取 S3 物件。

停止服務：各終端機按 `Ctrl+C`。

## 3. 執行測試

```powershell
cd D:\note\github\arch\backend
.\.venv\Scripts\python.exe -m pytest -q
cd ..
node --test frontend\tests\*.test.js
```