# PART3 第3天作業：HTTPS 服務器 CPU / 內存利用率 API（FastAPI + Nginx + Docker Compose）

環境：`~/aiops_vibe_coding_2026/03_api_integration/.venv`（fastapi、uvicorn、requests）

| 檔案 | 說明 |
|---|---|
| `day03_01_usage.py` | 任務1：讀 `/proc/stat` 兩次（間隔 1 秒）算 CPU%，讀 `/proc/meminfo` 用 (MemTotal−MemAvailable)/MemTotal 算內存%；FastAPI 提供 `GET /api/system/usage` |
| `Dockerfile` / `.dockerignore` | api 映像（python:3.13-slim + fastapi + uvicorn，監聽 8000） |
| `nginx.conf` | Nginx 443 TLS，`/api/` 轉發到 `http://api:8000` |
| `compose.yaml` | api + nginx 兩個服務；宿主機 `/proc/stat`、`/proc/meminfo` 唯讀掛進 api；nginx 對外 18443 |
| `day03_02_client.py` | 任務2：Requests 以 `verify="tls/ca.cer"` 校驗證書後讀取 CPU / 內存 |
| `day03_spec_images/` | 題目 PDF 與文字版 |

`tls/`（ca.cer、server.crt、server.key）**不放進 Git**：依題目用 auto_cert.py 為 `fastapihomework.qytang.com` 自行簽發。

執行：

```bash
cd ~/ai-coding-day01/part3_day03
source ~/aiops_vibe_coding_2026/03_api_integration/.venv/bin/activate
python day03_01_usage.py                     # 任務1：本機直接印出
openssl verify -CAfile tls/ca.cer -verify_hostname fastapihomework.qytang.com tls/server.crt   # OK
docker compose up -d --build                 # api / nginx running
# /etc/hosts 加：<服務器IP>  fastapihomework.qytang.com
python day03_02_client.py                    # HTTP 200  CPU x%  内存 y%
docker compose down                          # 不用時關掉
```
