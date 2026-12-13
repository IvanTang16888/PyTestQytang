# PyTestQytang — AIOps Vibe Coding 2026 作業

網路工程師的 Python / AIOps 課程練習，依上課天數分資料夾。

| 資料夾 | 主題 |
|---|---|
| [day01/](day01/) | Python 基礎：字串、列表、字典、格式化輸出 |
| [day02/](day02/) | 正則表達式解析網路設備輸出 |
| [day03/](day03/) | SQLAlchemy ORM：設備 Inventory 系統 |
| [day04/](day04/) | Paramiko 多命令、ping 檢查、自動設定 RIP |
| [day05/](day05/) | ORM 設定備份表、show run HASH 變化偵測 |
| [part2_day01/](part2_day01/) | 第二部分 Day01：批量檢查 shutdown、模擬備份輪替（pathlib、datetime、shutil） |
| [part2_day02/](part2_day02/) | 第二部分 Day02：BGP 規劃資料入庫與查詢（PostgreSQL 容器、SQLAlchemy 5 表關聯） |
| [part2_day03/](part2_day03/) | 第二部分 Day03：Jinja2 產生 BGP 設定、Netmiko 多執行緒下發與自動核驗 |
| [part2_day04/](part2_day04/) | 第二部分 Day04：自訂 TextFSM 模板解析 show tcp brief all numeric |
| [part2_day05/](part2_day05/) | 第二部分 Day05：TCP 狀態入庫（psycopg2）+ Airflow 每 10 秒自動採集（Docker Compose） |
| [part2_day06/](part2_day06/) | 第二部分 Day06：Nornir 清單 + Jinja2 產生 eBGP 設定，並發下發存檔與核驗 |
| [part2_day07/](part2_day07/) | 第二部分 Day07：Excel 統一管理（pandas 校驗）+ ansible-runner 以 overridden 對齊 eBGP 設定並核驗 |

## 環境

- Python 3.13（虛擬環境）
- 套件清單：[requirements.txt](requirements.txt)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
