# 第二部分 Day 07 — Excel 統一管理 + ansible-runner 對齊 eBGP 設定與核驗

> 沿用 Day02～Day06 的 eBGP 規劃（C8Kv1 AS65001 ↔ C8Kv2 AS65002，Gi3 互聯，互相宣告 Loopback100）。這次 **Excel 是唯一資料來源**：Python 用 pandas 讀表、校驗、產生記憶體清單，再用 **ansible-runner** 呼叫 Playbook，以 4 個 resource module 的 `state: overridden` 讓設備與 Excel 一致。

| 檔案 | 內容 | 練習重點 |
|---|---|---|
| [bgp_plan.xlsx](bgp_plan.xlsx) | 5 張表：devices / interfaces / bgp / neighbors / networks（目前是任務 3 修改後的版本） | 全部儲存格都是文字；空白保持空白 |
| [excel_plan.py](excel_plan.py) | 任務 1：`load_sheets` → `validate`（②③④）→ `read_plan` → `inventory`；直接執行印設備摘要 | `dtype=str, keep_default_na=False`、`ipaddress`、不合格 → `ValueError` |
| [align_runner.py](align_runner.py) | `run_playbook(verify_only)`：`ansible_runner.run(inventory=字典, extravars=…)` | `TemporaryDirectory`、`project_dir`、`rc` / `status` → `RuntimeError` |
| [day07_01_align.py](day07_01_align.py) | 任務 2 對齊入口（`verify_only=False`） | — |
| [day07_02_align.yml](day07_02_align.yml) | ① 身份檢查 ② check_mode 預覽 + 管理口保護 ③ overridden 對齊並存檔 | `any_errors_fatal`、`register`、`block` + `when` |
| [bgp_verify.py](bgp_verify.py) | Netmiko 只讀核驗：鄰居 Established、對端 /32 來自 BGP、`ping … source Loopback100` 5/5 | 對端與前綴都從 Excel 推出，不寫死 IP |
| [day07_03_verify.py](day07_03_verify.py) | 任務 2 核驗入口（`verify_only=True` → BGP 核驗 → 兩行結論） | — |
| [ansible.cfg](ansible.cfg) | `collections_path = ./collections`、paramiko 連線設定 | 只讀作業資料夾裡的 collection |
| [requirements.yml](requirements.yml) | cisco.ios 11.4.1、ansible.netcommon 8.5.2、ansible.utils 6.0.2 | 版本固定 |
| [work/](work/) | `C8Kv1-verify.txt`、`C8Kv2-verify.txt`：核驗指令原文 | — |
| [day07_spec_images/](day07_spec_images/) | 題目附圖 11 張 | — |

> 每支 `.py` 和 playbook 都有 `_commented` 學習版，執行結果相同。

## 流程

```
bgp_plan.xlsx ──pandas──▶ excel_plan.py ──ansible_runner──▶ day07_02_align.yml ──SSH──▶ C8Kv1 / C8Kv2
 (5 張表)               read_plan() 校驗               ① 身份檢查（只讀）
                        inventory() 記憶體清單          ② check_mode 預覽；管理口有待執行命令 → 兩台都停
                                                       ③ overridden 對齊；有改到才 write memory
day07_03_verify.py：同一個 playbook 只跑 ①②（四項無差異 = 配置一致）→ bgp_verify.py
```

## 執行方式

```bash
cd part2_day07
source ../.venv/bin/activate                                      # 一定要 activate：runner 要找到 ansible-playbook
ansible-galaxy collection install -r requirements.yml -p ./collections   # clone 後第一次執行（collections/ 不入庫）

python excel_plan.py          # 任務 1：設備摘要
python day07_01_align.py      # 任務 2：對齊（第一次 changed>0，之後 changed=0）
python day07_03_verify.py     # 任務 2：只讀核驗
```

> 帳密寫在 bgp_plan.xlsx 的 devices 表（題目規定憑據只在 Excel 填一次；這是 Lab 帳號）。

## 預期結果

| 程式 | 重點輸出 |
|---|---|
| excel_plan | `C8Kv1  10.1.1.1  4  1  1`、`C8Kv2  10.1.1.2  4  1  1` |
| align（首次） | 兩台 `failed=0 unreachable=0`（本 Lab：`ok=12 changed=9 skipped=1`），最後印 `对齐完成；…` |
| verify | `C8Kv1     配置一致  邻居正常  对端路由正常  主机路由ping 5/5`（C8Kv2 同） |
| align（Excel 不變再跑） | 兩台 `changed=0`（`ok=11 skipped=2`） |
| 任務 3 | 只改 Excel 3 格（C8Kv1 Lo100 → 10.101.1.11、描述 BGP-PREFIX-EXCEL、networks 宣告）→ align（C8Kv1 changed=7、C8Kv2 0）→ verify 通過；C8Kv2 學到 10.101.1.11/32，舊的 10.101.1.1 `% Subnet not in table` |

## 筆記

- **`l3_target` 要寫 redirects / unreachables 4 個都 `True`**：cisco.ios 11.4.1 的 `ios_l3_interfaces` 用 overridden 時，沒寫就會主動下 `no ip redirects`、`no ipv6 unreachables`…，連管理口 Gi1 也有待執行命令 → 管理口保護每次都擋下。
- **`bgp_target` 要寫 `log_neighbor_changes: True`**：建立 `router bgp` 時 IOS-XE 會自動加 `bgp log-neighbor-changes`；不寫的話第 2 次對齊會下 `no bgp log-neighbor-changes`，changed 不會是 0。
- **管理口保護**：比對 ② 預覽的 commands 裡有沒有 `interface GigabitEthernet1`；加上 `any_errors_fatal: true`，一台不符兩台都不下發。
- **check_mode 的 changed 也會算進 PLAY RECAP**：首次對齊 changed=9 = 4 個預覽 + 4 個對齊 + 1 次存檔。
- **IOS 的 ping 不支援 `| include`**，所以取整段輸出再用正則抓 `(5/5)`。
- **測試技巧**：對齊前 `copy running-config bootflash:pre_day07.cfg`，測完 `configure replace bootflash:pre_day07.cfg force` 就能還原成乾淨狀態重來。
