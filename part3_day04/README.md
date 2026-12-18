# PART3 第4天作業：擴展 NetBox Webhook，同步接口描述與 IPv4（FastAPI + Netmiko 設備 REST API）

沿用第10課的 NetBox、netbox-worker 與 FastAPI 設備 API（compose 專案 `lesson10-simple-fastapi`）。

| 檔案 | 說明 |
|---|---|
| `webhook.py` | 改寫課堂模組：接口事件用 `snapshots.prechange / postchange` 只取變化的 `enabled`、`description`；IP 地址事件用 `assigned_object_type / assigned_object_id` 加 NetBox `GET /api/dcim/interfaces/<id>/` 查出所屬接口，只送新的 `ip`。只處理 C8Kv1 / Loopback1090，有變化才呼叫一次課堂 `PATCH /devices/C8Kv1/interfaces/Loopback1090`；其他（別的接口、IPv6、未分配、只改備註）回 `{"result": "ignored"}` |
| `day04_spec_images/` | 題目 PDF 與文字版 |

部署位置：課堂資料夾 `03_api_integration/lesson10_fastapi_webhooks/lab/02_device_api/interface_api/webhook.py`（替換同名檔）。

- 本機課堂 `app.py` 第82行改為 `on_event(payload, API_TOKEN)`，以符合題目的 `on_event(payload, token)` 入口（原版備份 `app old.py`）。
- 重建：在 `02_device_api/` 執行 `docker compose up -d --build api`（需先 `export NETBOX_TOKEN=<NetBox v2 令牌>`）。
- NetBox 事件規則：A = DCIM › Interface / Object updated；B = IPAM › IP Address / Object created + updated；兩條都指向課堂的 `fastapi webhook`。
- Webhook 用 HTTPS 投遞，NetBox worker（Python 3.14）會嚴格檢查憑證；nginx 的伺服器憑證必須帶 Subject / Authority Key Identifier，否則報 `Missing Authority Key Identifier`。

驗證（2026-12-18，C8Kv1 `show running-config interface Loopback1090`）：

| 步驟 | 保存頁面 · 改了什麼 | PATCH 請求體 | 啟停 | 描述 | IPv4 |
|---|---|---|---|---|---|
| 起點 | — | — | 啟用 | （空） | 192.0.2.21/32 |
| ① | 接口頁 · 取消 Enabled | `{"enabled": false}` | ★ shutdown | （空） | 192.0.2.21/32 |
| ② | 接口頁 · 填 Description | `{"description": "H17-uplink"}` | shutdown | ★ H17-uplink | 192.0.2.21/32 |
| ③ | 接口頁 · 勾 Enabled + 改 Description | `{"enabled": true, "description": "H17-core"}` | ★ 啟用 | ★ H17-core | 192.0.2.21/32 |
| ④ | IP 地址頁 · .21 → .22 | `{"ip": "192.0.2.22/32"}` | 啟用 | H17-core | ★ 192.0.2.22/32 |
