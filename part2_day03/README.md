# 第二部分 Day 03 — Jinja2 產生 BGP 設定、Netmiko 下發並自動核驗

> 沿用 Day02 存在 PostgreSQL 的 eBGP 規劃，用 Jinja2 模板產生兩台 C8Kv 的介面 + BGP 設定，再用 Netmiko 多執行緒推下去，最後自動檢查 BGP 鄰居、路由、ping。

| 檔案 | 任務 | 練習重點 |
|---|---|---|
| [bgp_models.py](bgp_models.py) | 跟 Day02 同一份 ORM 模型（註解版見 [../part2_day02/bgp_models_commented.py](../part2_day02/bgp_models_commented.py)） | — |
| [templates/interfaces.j2](templates/interfaces.j2) | 介面模板：description、ip address、no shutdown、exit | `{% for %}`、`{{ i.name }}` |
| [templates/bgp.j2](templates/bgp.j2) | BGP 模板：router bgp、router-id、neighbor、address-family、network | 兩個 for 迴圈（neighbors / networks） |
| [day03_01_render.py](day03_01_render.py) | 任務 1：只讀資料庫，每台印「C8Kv1 AS65001 配置已生成」+ 設定 | `Template(read_text(), trim_blocks, lstrip_blocks)`、`render(變數=值)` |
| [day03_02_apply.py](day03_02_apply.py) | 任務 2：下發 + `write mem`，再重試核驗，原文存到 `work/` | `ThreadPoolExecutor`、`send_config_set(error_pattern=)`、`save_config()`、重試迴圈、字串拆解 |
| [work/C8Kv1-verify.txt](work/C8Kv1-verify.txt)、[work/C8Kv2-verify.txt](work/C8Kv2-verify.txt) | 核驗原文（每輪 4 個指令的完整輸出，標第幾輪） | — |

> 每支 `.py` 都有 `_commented.py` 學習版（加中文註解），執行結果相同。

## 執行方式

```bash
cd part2_day02 && docker compose up -d      # Day02 的資料庫要先起來（資料在 volume）
cd ../part2_day03
source ../.venv/bin/activate                # 需要 sqlalchemy、psycopg2-binary、jinja2、netmiko
python day03_01_render.py                   # 只印設定，不碰設備
python day03_02_apply.py                    # 真的推到 10.1.1.1 / 10.1.1.2
```

> Lab 每次重新部署，路由器都是乾淨的（沒有 BGP）→ 開機後先跑一次 `day03_02_apply.py`，後面的作業（Day04、Day05）才看得到 179。

## 執行結果（任務 1，節錄 C8Kv1）

```
C8Kv1 AS65001 配置已生成
interface GigabitEthernet3
 description EBGP-TO-C8Kv2
 ip address 172.16.2.1 255.255.255.0
 no shutdown
 exit
interface Loopback100
 description BGP-PREFIX
 ip address 10.101.1.1 255.255.255.255
 no shutdown
 exit

router bgp 65001
 bgp router-id 10.101.1.1
 bgp log-neighbor-changes
 neighbor 172.16.2.2 remote-as 65002
 address-family ipv4 unicast
  neighbor 172.16.2.2 activate
  network 10.101.1.1 mask 255.255.255.255
 exit-address-family
 exit
```

任務 2 的核驗原文看 [work/C8Kv1-verify.txt](work/C8Kv1-verify.txt)：前 3 輪 BGP 還在 Idle / PfxRcd 0、ping 0/5，第 4 輪收斂後 PfxRcd 1、Known via "bgp 65001"、ping 5/5。這就是要重試的原因。

## 參考圖（題目附圖）

| 圖 | 內容 |
|---|---|
| [workflow_fig1.png](workflow_fig1.png) | 整體流程：資料庫 → 模板 → 下發 → 核驗 |
| [db_schema_fig2.png](db_schema_fig2.png) | 5 張表的關聯 |
| [ebgp_plan_fig2.png](ebgp_plan_fig2.png) | 兩台 eBGP 規劃（AS、IP、鄰居、3 項驗收） |
| [task1_expected_config.png](task1_expected_config.png) | 任務 1 預期產生的設定 |
| [task2_requirements.png](task2_requirements.png) | 任務 2 要求 |
| [task2_expected_output.png](task2_expected_output.png) | 任務 2 預期終端輸出 |
| [task2_verify_files.png](task2_verify_files.png) | 任務 2 核驗檔格式 |

## 筆記

- 模板裡的變數名稱 = `render()` 的參數名稱：`render(bgp=router.bgp)` → 模板寫 `{{ bgp.local_as }}`。屬性名稱打錯**不會報錯，只會印空白**，要看輸出才知道。
- `%}` 後面多一個空格，`trim_blocks` 就失效 → 多出空行。
- `with Session as session` 少了括號會錯，要寫 `Session()`。
- 在 `with Session()` 裡面先把要用的值放進 dict；session 關掉後再點 `router.bgp` 會 lazy load 失敗。
- `send_config_set` 預設設備回 `% Invalid` 也不會報錯，要加 `error_pattern` 才擋得住。
- BGP 從下發到 Established 要幾十秒 → 核驗要重試（最多 6 輪、每輪隔 10 秒），而且每一輪原文都要存下來。
- `show ip bgp summary` 鄰居那行最後一欄：還沒起來是 `Idle` / `Active`，起來後才是收到的前綴數。
