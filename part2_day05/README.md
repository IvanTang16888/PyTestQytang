# 第二部分 Day 05 — TCP 狀態入庫 + Airflow 每 10 秒自動採集

> 把 Day04 的 TCP 解析結果存進 PostgreSQL（3 張表），用 Airflow 2.10.5 每 10 秒跑一次採集，再用 JOIN 查回來。全部跑在 Docker Compose 裡，容器接上 lab 的 `two-c8kv-mgmt` 網路直連路由器。

| 檔案 | 內容 | 練習重點 |
|---|---|---|
| [compose.yml](compose.yml) | postgres（healthcheck）→ init（一次性跑 init.sql）→ airflow（standalone） | `depends_on` 的 `service_healthy` / `service_completed_successfully`、`restart: "no"`、external network、`:ro` 掛載 |
| [Dockerfile](Dockerfile) | `apache/airflow:2.10.5` + netmiko 4.6.0、ntc-templates 7.8.0、psycopg2-binary 2.9.11 | `FROM`、`RUN pip install --no-cache-dir` |
| [init.sql](init.sql) | 題目給的：建 `airflow`、`tcp_homework` 兩個 DB，3 張表，放 2 台設備 | `\gexec`、`ON CONFLICT`、`INET`、`CHECK`、`UNIQUE` |
| [day04_01_tcp.py](day04_01_tcp.py) | Day04 改成可 import：`if __name__ == '__main__'`，解析順序 自定义模板 → NTC自带模板 → 原文 | 回傳 3 個值、`try/except` 一路往下試 |
| [templates/](templates/) | 從 Day04 複製的 index + tcp_brief.textfsm | — |
| [tcp_store.py](tcp_store.py) | 連線參數、篩選去重、`save_success`（一個交易換掉明細）、`save_failure` | psycopg2、`with conn:` 交易、`%s` 參數 |
| [day05_01_collect_store.py](day05_01_collect_store.py) | 任務 1：兩台同時採集入庫，有失敗就 raise | `ThreadPoolExecutor` + `lambda`、`type(e).__name__` |
| [dags/day05_02_tcp_dag.py](dags/day05_02_tcp_dag.py) | 任務 2：DAG `homework_tcp`，每 10 秒 | `timedelta(seconds=10)`、`catchup=False`、`max_active_runs=1`、`context['run_id']` |
| [day05_03_query.py](day05_03_query.py) | 任務 3：唯讀查詢，印設備狀態 + 兩個 JOIN 表格 | `JOIN ... ON`、表別名、`set_session(readonly=True)` |

> 每支 `.py` 都有 `_commented.py` 學習版，執行結果相同。DAG 的註解版放在外層 [day05_02_tcp_dag_commented.py](day05_02_tcp_dag_commented.py)，**不放 dags/**，不然 Airflow 會看到兩個 `homework_tcp`。

## 表結構

```
aiops_device ─┬─< aiops_tcp_established  (device_id → aiops_device.id)
              └─< aiops_tcp_listener     (device_id → aiops_device.id，只放 IPv4)
```

`aiops_device` 記狀態：`status`（pending / ok / failed）、`error_type`、`collected_at`（最後一次成功）、`attempted_at`（最後一次嘗試）、`run_id`。

## 執行方式

```bash
cd part2_day05
docker compose up -d --build                 # 第一次要 build；init 跑完會是 Exited (0)
docker compose ps -a

docker compose exec airflow python /opt/course/day05_01_collect_store.py   # 任務 1
docker compose exec airflow python /opt/course/day05_03_query.py           # 任務 3

# Airflow 網頁 http://<主機>:18080，帳號 admin
docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt
```

> Lab 重新部署後先跑 `part2_day03/day03_02_apply.py` 把 BGP 推回去。

## 任務 3 測試步驟

| 步驟 | 路由器上做什麼 | 查詢結果 |
|---|---|---|
| 正常 | — | 4 條 ESTAB（含 BGP 179），10 條 IPv4 侦听 |
| 測試 1 | C8Kv1 `router bgp 65001` → `neighbor 172.16.2.2 shutdown` | BGP 連線 0 條，但 179 侦听還在（2 條） |
| 測試 2 | 兩台 `no router bgp 65001` / `no router bgp 65002` | 179 侦听也沒了（剩 8 條） |
| 復原 | 跑 `part2_day03/day03_02_apply.py` | BGP 回來（本地 port 會換一個新的） |
| 結束 | Airflow 網頁把 `homework_tcp` 暫停 | — |

## 參考圖（題目附圖）

[goal.png](goal.png)、[db_schema_fig1.png](db_schema_fig1.png)、[flow_fig2.png](flow_fig2.png)、[task1_layout.png](task1_layout.png)、[task1_files.png](task1_files.png)、[task1_init_sql.png](task1_init_sql.png)、[task1_rules.png](task1_rules.png)、[task1_expected_task2_req.png](task1_expected_task2_req.png)、[task2_expected.png](task2_expected.png)、[task3_requirements.png](task3_requirements.png)、[task3_expected.png](task3_expected.png)、[task3_test1.png](task3_test1.png)、[task3_test2.png](task3_test2.png)

## 筆記

- **不會累加**：每次成功都在同一個交易裡「先刪這台的舊明細 → 再寫新的」，跑幾次筆數都一樣。
- **失敗保留舊資料**：`save_failure` 只改設備那一行（status=failed、attempted_at），明細不動；`collected_at` 不更新，所以看得出最後一次成功是什麼時候。
- `with conn:` 是交易（成功 commit、出錯 rollback），**不會關連線** → 還要 `finally: conn.close()`。
- `run_id` 裡的時間是排程區間的**開始**，實際執行大約晚 10 秒。
- `neighbor shutdown` 只拆掉 session，179 還在 LISTEN；`no router bgp` 才會連 179 的侦听一起拿掉。
- 測試時 ESTAB 多出一條 192.168.1.112 → 是自己 MobaXterm 的 SSH，不是累加。
- Cursor 曾經把 Dockerfile 清空 → build 前先 `wc -c Dockerfile` 看一下。
- 不要 `docker compose down -v`，`-v` 會把 pgdata volume 一起刪掉。
