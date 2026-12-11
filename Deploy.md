# AWS EC2 雙機部署（web01 / web02）

適用：Ubuntu 24.04、兩台 EC2、同一個 Application Load Balancer（ALB）、同一個 MySQL 資料庫。流程要在 **web01 和 web02 各做一次**。

```text
瀏覽器 ── HTTPS ──> ALB ── HTTP:80 ──> web01 / web02
                                      Nginx ──> FastAPI 127.0.0.1:8000
                  web01、web02 ──> 同一個 MySQL
```

## 1. AWS 網路設定

- ALB：HTTPS 443 使用 ACM 憑證；HTTP 80 可設定重新導向至 HTTPS。Target group 指向兩台 EC2 的 HTTP 80，健康檢查路徑設為 `/api/health`。
- Web security group：Inbound HTTP 80 **只允許 ALB security group**；SSH 僅限管理 IP，或使用 Systems Manager。
- MySQL security group：Inbound MySQL 3306 只允許 Web security group。不要將資料庫開放給 `0.0.0.0/0`。
- 優先讓兩台 EC2 直接連同一個私有 RDS endpoint。若必須用 SSH tunnel，**web01 和 web02 各自**都要維持一條到同一資料庫的 tunnel；本機的 `127.0.0.1:3307` tunnel 不會自動存在 EC2 上。

## 2. 部署程式（兩台都執行）

將相同的 release/commit 安全部署至兩台，例如 `/opt/ych/app`。不要把 `.env`、密碼或 SSH 私鑰放進 Git。

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx git
sudo useradd --system --create-home --shell /usr/sbin/nologin ych
sudo mkdir -p /opt/ych
sudo chown ych:ych /opt/ych
```

部署相同的 release tag 至兩台；私有 repository 使用 deploy key 或 CI artifact，不要把 token 寫進命令或文件：

```bash
sudo -u ych git clone <repository-url> /opt/ych/app
sudo -u ych git -C /opt/ych/app checkout <same-release-tag>
```

建立環境並安裝依賴：

```bash
sudo -u ych python3 -m venv /opt/ych/app/backend/.venv
sudo -u ych /opt/ych/app/backend/.venv/bin/pip install -r /opt/ych/app/backend/requirements.txt
sudo -u ych cp /opt/ych/app/backend/.env.example /opt/ych/app/backend/.env
sudo chmod 600 /opt/ych/app/backend/.env
```

編輯 `/opt/ych/app/backend/.env`，兩台設定相同的資料庫、JWT 與網站參數：

```dotenv
API_HOST=127.0.0.1
API_PORT=8000
MYSQL_HOST=<同一個 RDS endpoint>
MYSQL_PORT=3306
MYSQL_DATABASE=<資料庫名稱>
MYSQL_USER=<應用程式帳號>
MYSQL_PASSWORD=<資料庫密碼>
AUTO_MIGRATE=true
JWT_SECRET=<至少 32 字元的隨機值；兩台必須相同>
COOKIE_SECURE=true
CORS_ORIGINS=https://<正式網域>
S3_PUBLIC_URL_TEMPLATE=https://{bucket}.s3.amazonaws.com/{key}
```

若每台都使用本機 tunnel，改設 `MYSQL_HOST=127.0.0.1`、`MYSQL_PORT=3307`。確認 `work_images` 使用的 S3 圖片前綴已設定公開讀取；只公開圖片前綴，不要公開含私人檔案的 bucket。`.env` 檔案只能留在伺服器，權限限縮為服務帳號可讀。

## 3. 設定同源 API 網址

正式站經 ALB/Nginx 使用同一個 HTTPS 網域；目前前端預設會連到 `https://網域:8000/api`，因此部署版的 **7 個 HTML 頁面**都要在 `<script src="main.js">` 前加入：

```html
<script>window.YCH_API_BASE = `${location.origin}/api`;</script>
```

## 4. 設定 systemd（兩台都執行）

以 `sudo nano /etc/systemd/system/ych-api.service` 建立檔案並貼上：

```ini
[Unit]
Description=YCH Architecture API
After=network-online.target
Wants=network-online.target

[Service]
User=ych
Group=ych
WorkingDirectory=/opt/ych/app/backend
ExecStart=/opt/ych/app/backend/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

啟動並確認：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ych-api
sudo systemctl status ych-api --no-pager
curl -fsS http://127.0.0.1:8000/api/health
```

`AUTO_MIGRATE=true` 會在啟動時執行 Alembic migrations。若資料庫還是舊式 `works(work_id, display_name, work_details, ...)`，revision `0003_legacy_catalog_workspaces` 會保留並映射既有資料，將數字 `id` 設為主鍵、保留 `work_id` 唯一並建立數字圖片關聯，另建立工作區所需的進度／審核表；`0004_legacy_workspace_insert_compat` 讓舊欄位不會阻擋 ORM 新增作品。**先備份資料庫，並在 debug 副本成功驗證再部署正式 DB。** web01、web02 必須連到同一個 MySQL；程式使用 MySQL `GET_LOCK` 序列化 migration，仍應逐台部署、確認健康後再更新另一台。

## 5. 建立初始管理員與員工帳號

等至少一台 API 已成功啟動並完成 migration 後，**只在 web01 執行一次**（兩台共用同一個 MySQL，不能各建立一次）。此指令會互動式詢問帳號、Email 和密碼；密碼至少 12 個字元，輸入時不會顯示：

```bash
sudo -u ych -H bash -c 'cd /opt/ych/app/backend && .venv/bin/python -m scripts.create_admin'
```

完成後到 `https://<正式網域>/login.html` 用該管理員帳號登入，在管理後台的「使用者管理」分頁建立員工帳號；選擇「員工」角色並設定至少 12 字元的初始密碼。帳號存於共用 MySQL，不需要在 web02 重建。

## 6. 設定 Nginx 與 ALB

在兩台建立 Nginx site：

```bash
sudo cp /opt/ych/app/docs/nginx.conf.example /etc/nginx/sites-available/ych
sudo nano /etc/nginx/sites-available/ych
sudo ln -s /etc/nginx/sites-available/ych /etc/nginx/sites-enabled/ych
```

修改 `server_name` 為 `_`、`root` 為 `/opt/ych/app/frontend`，並將 `listen` 設成 `80 default_server;`；確認 `/api/` proxy 到 `http://127.0.0.1:8000/api/`。若 `/etc/nginx/sites-enabled/default` 存在，先停用它，避免搶先接收 ALB 流量。

```bash
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl reload nginx
curl -fsS http://127.0.0.1/api/health
```

將 web01、web02 都註冊至 ALB target group，等待兩台健康檢查成功後，再將正式網域指向 ALB。部署新版本時兩台使用相同 commit，先更新一台並確認 target healthy，再更新另一台。

## 7. 故障排查

```bash
sudo journalctl -u ych-api -n 100 --no-pager
sudo tail -n 100 /var/log/nginx/error.log
```

檢查 ALB target health、MySQL security group、每台的 `.env`、S3 圖片前綴權限，以及前端是否設定 `YCH_API_BASE`。不要在聊天或 Git 中貼出 `.env`、密碼、金鑰或含簽名的圖片網址。