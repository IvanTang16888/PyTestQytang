# 第二部分 Day 04 — 自訂 TextFSM 模板解析 show tcp brief all numeric

> ntc-templates 沒有 `show tcp brief all numeric` 的模板，所以自己寫一個 TextFSM 模板 + index，再用 ntc 的 `parse_output` 指定自己的模板資料夾來解析。Python 裡不寫 regex，只做篩選和排序。

| 檔案 | 內容 | 練習重點 |
|---|---|---|
| [templates/tcp_brief.textfsm](templates/tcp_brief.textfsm) | 5 個欄位：本地地址、本地 port、遠端地址、遠端 port、狀態 | `Value`、`Start`、`${VAR}`、`-> Record`、`$$` |
| [templates/index](templates/index) | 把 `cisco_ios` + 這個指令對應到上面的模板 | `sh[[ow]]` 縮寫寫法、Platform = Netmiko 的 device_type |
| [day04_01_tcp.py](day04_01_tcp.py) | SSH 兩台 → 解析 → 印「已建立的 TCP 连接」和「IPv4 侦听端口」兩個表 | `parse_output(template_dir=)`、`sort(key=lambda: (int(port), addr))`、空結果處理 |

> `day04_01_tcp_commented.py` 是加中文註解的學習版，執行結果相同。

## 模板逐行說明

```
Value LOCAL_ADDR (\S+)
Value LOCAL_PORT (\d+)
Value FOREIGN_ADDR (\S+)
Value FOREIGN_PORT (\d+|\*)
Value STATE (\S+)

Start
  ^\S+\s+${LOCAL_ADDR}\.${LOCAL_PORT}\s+${FOREIGN_ADDR}\.${FOREIGN_PORT}\s+${STATE}\s*$$ -> Record
```

| 片段 | 對到什麼 | 範例 |
|---|---|---|
| `^\S+` | 第一欄 TCB（16 進位或 `------------`），不存 | `7F2C1A3B4C50` |
| `${LOCAL_ADDR}\.${LOCAL_PORT}` | `\S+` 先吃到底再退回，所以是在**最後一個點**切開 | `10.1.1.1.22` → `10.1.1.1` + `22` |
| `${FOREIGN_ADDR}\.${FOREIGN_PORT}` | 同上；LISTEN 的遠端是 `*.*` → port 允許 `\*` | `*.*` → `*` + `*` |
| `${STATE}` | 狀態 | `ESTAB`、`LISTEN` |
| `\s*$$` | 行尾（TextFSM 裡 `$` 要寫兩個） | — |

輸出最後幾行是 Linux 風格（`tcp 0.0.0.0:830 ...`，用冒號分 port），對不到這條規則 → 自動略過。

## 執行方式

```bash
source .venv/bin/activate
cd part2_day04
python day04_01_tcp.py
```

> 要先跑過 `part2_day03/day03_02_apply.py`，BGP 起來才會看到 179 的連線和侦听。

## 筆記

- index 的 Platform 要跟 Netmiko 的 `device_type` 一模一樣（`cisco_ios`）。
- `parse_output` 回傳 list of dict，key 是 `Value` 名稱的**小寫**：`row['local_addr']`。
- 排序 port 要轉 `int`，不然字串比較 `'179' < '22'`。
- IPv4 / IPv6 分辨：IPv4 地址裡有 `.`，IPv6（`::`）沒有。
- 模板一行都沒對到 → `rows` 是空 list → 印原文並報解析失敗，不要默默印空表。
