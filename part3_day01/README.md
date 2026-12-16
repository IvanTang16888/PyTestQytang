# PART3 第1天作業：API 系統聯動（Requests 取數）

環境：`~/aiops_vibe_coding_2026/03_api_integration/.venv`（requests、bs4、openpyxl 3.1.5、ntc_templates）

| 檔案 | 說明 |
|---|---|
| `day01_01_catalog.py` | 任務1：抓取 https://vip.qytang.com/evolution/ 2026 年課程卡片，寫入 `进化论2026.xlsx`（工作表 2026：期号／主题／录像条数），終端印出「N 期，M 条录像」 |
| `进化论2026.xlsx` | 任務1 產出（2026-12-16：18 期，23 条录像） |
| `day01_02_inventory.py` | 任務2：HTTPS Basic 認證請求 C8Kv1 `/level/15/exec/-/show/inventory/CR`，取出內層 PRE 的命令回顯，用 NTC-Templates 解析，印出 NAME／PID／SN（SN 空的顯示「—」） |
| `day01_spec_images/` | 題目 PDF 與文字版 |

任務2 實驗準備（C8Kv1，重新部署後要再做一次）：

```
configure terminal
ip http secure-server
ip http authentication local
end
```

執行：

```bash
cd ~/ai-coding-day01/part3_day01
source ~/aiops_vibe_coding_2026/03_api_integration/.venv/bin/activate
python day01_01_catalog.py      # 18 期，23 条录像
python day01_02_inventory.py    # NAME / PID / SN 三欄
```
