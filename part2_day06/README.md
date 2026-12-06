# 第二部分 Day 06 — Nornir 清單 + Jinja2 產生 eBGP 設定，並發下發與核驗

> 沿用 Day02、Day03 的 eBGP 規劃（C8Kv1 AS65001 ↔ C8Kv2 AS65002，Gi3 互聯，互相宣告 Loopback100），這次改用 **Nornir** 組織清單和任務：YAML 清單 → Jinja2 預覽 → 並發下發存檔 → 並發核驗。

| 檔案 | 內容 | 練習重點 |
|---|---|---|
| [inventory/hosts.yaml](inventory/hosts.yaml) | C8Kv1、C8Kv2：`hostname`、`groups: [c8kv]`、`data`（type、AS、router-id、interfaces、neighbors、networks） | 每台設備自己的規劃 |
| [inventory/groups.yaml](inventory/groups.yaml) | `c8kv`：`platform: cisco_ios`、`data.address_family: ipv4` | 組內共用值，兩台繼承 |
| [inventory/defaults.yaml](inventory/defaults.yaml) | `{}` | 本題沒有預設值；帳密從環境變數給 |
| [templates/interfaces.j2](templates/interfaces.j2) | Gi3 + Loopback100 介面設定 | `host["interfaces"]`、`{% for %}` 頂格 |
| [templates/bgp.j2](templates/bgp.j2) | `router bgp`、neighbor、address-family、network | `host["address_family"]` 來自組 |
| [day06_01_preview.py](day06_01_preview.py) | 任務 1：篩選 2 台 → `configure`（2 個 `template_file`）→ `print_result` → 存 `work/C8Kv1-config.txt` | `InitNornir`、`F(type='router')`、自訂任務、不連設備 |
| [day06_02_push.py](day06_02_push.py) | 任務 2-1：`deploy` = configure → `netmiko_send_config` → `netmiko_save_config` | 重用任務 1、`error_pattern`、帳密放 defaults 層 |
| [day06_03_verify.py](day06_03_verify.py) | 任務 2-2：4 個指令、3 項檢查、最多 6 輪重試、3 張表 + `work/C8Kv1-verify.txt` | `netmiko_send_command`、`task.nornir.inventory` 找對端、沿用 Day03 解析 |
| [work/](work/) | 預覽產生的完整設定、核驗原文 | — |

> 每支 `.py` 都有 `_commented.py` 學習版，執行結果相同。

## 清單層級

```
hosts.yaml   C8Kv1 / C8Kv2 的 data（各自的規劃）
   ↓ 找不到再往下找
groups.yaml  c8kv：platform、address_family（共用）
   ↓
defaults.yaml {}（帳密由程式設在 defaults 層：NET_DEVICE_USER / NET_DEVICE_PASSWORD）
```

## 執行方式

```bash
cd part2_day06
source ../.venv/bin/activate          # 需要 nornir、nornir-jinja2、nornir-netmiko、nornir-utils
source ~/.aiops_env                   # NET_DEVICE_USER / NET_DEVICE_PASSWORD（新終端機會自動載入）

python day06_01_preview.py            # 任務 1：只預覽，changed : False
python day06_02_push.py               # 任務 2-1：推送 + write mem，changed : True
python day06_03_verify.py             # 任務 2-2：核驗，產生 work/C8Kv1-verify.txt、work/C8Kv2-verify.txt
```

> 起始狀態：兩台沒有本題的 eBGP 設定（Lab 重新部署後就是乾淨的）。

## 預期結果

| 程式 | 重點輸出 |
|---|---|
| preview | `configure*** / * C8Kv1 ** changed : False`，兩個 `template_file`，最後 `C8Kv1 完整配置已保存: work/C8Kv1-config.txt` |
| push | 主機 `changed : True`；`configure`、`template_file` 仍是 False；`netmiko_send_config`、`netmiko_save_config` 是 True（`write mem` → `[OK]`） |
| verify | `BGP邻居 172.16.2.2 65002 1`、`BGP路由 10.102.2.2/32 BGP 172.16.2.2`、`连通性 Loopback100 10.102.2.2 5/5` |

## 參考圖（題目附圖）

[goal_ebgp_plan_fig1.png](goal_ebgp_plan_fig1.png)、[task1_inventory_fig2.png](task1_inventory_fig2.png)、[task1_expected_task2_req.png](task1_expected_task2_req.png)、[task2_expected_push.png](task2_expected_push.png)、[task2_expected_verify.png](task2_expected_verify.png)、[task2_verify_files_standard.png](task2_verify_files_standard.png)

## 筆記

- **nornir_jinja2 只開 `trim_blocks`，沒開 `lstrip_blocks`**：`{% for %}` 前面有空白會跑到下一行開頭，所以標籤要頂格寫。另外預設 `StrictUndefined`，欄位打錯直接報錯（Day03 是默默變空白）。
- **changed 怎麼算**：自訂任務回傳的 `Result` 預設 `changed=False`；主機那一行是看所有子任務，有一個 True 就是 True。
- **帳密不進檔案**：`routers.inventory.defaults.username = os.environ[...]`，YAML 和 Git 裡都沒有密碼。
- **核驗為什麼要重試**：剛推完時鄰居已 Established 但 PfxRcd 還是 0，等一下才會收到路由。
