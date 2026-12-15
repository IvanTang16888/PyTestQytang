# 第二部分 Day 08 — NetBox 取代資料庫做 eBGP 規劃來源

> 沿用 Day03 的 eBGP 規劃（C8Kv1 AS65001 ↔ C8Kv2 AS65002，Gi3 互聯，互相宣告 Loopback100）。這次規劃存在**第08課的 NetBox**：介面、IP 用 NetBox 物件，BGP 參數放在設備的 Local Config Context `homework_bgp`。Python 每次用 pynetbox 重新查詢，再交給 Day03 的渲染、下發與核驗。

| 檔案 | 內容 |
|---|---|
| [day08_01_read_netbox.py](day08_01_read_netbox.py) | `read_plans()`：查兩台設備的 Primary IPv4、Gi3 / Loopback100 的 IPv4 與描述、`homework_bgp`，整理成 Day03 結構的規劃列表；資料不完整就報錯。直接執行印兩行摘要並匯出 `work/netbox_plan.json` |
| [day08_02_apply.py](day08_02_apply.py) | 下發入口：`APPLY_CONFIG = False` 只預覽；`True` 預覽 → 下發存檔 → 核驗 |
| [day03_01_render.py](day03_01_render.py) | Day03 渲染整理成 `preview(plans)`，寫 `work/<設備>.cfg` |
| [day03_02_apply.py](day03_02_apply.py) | Day03 下發整理成 `apply_all()`，兩台並行，寫 `work/<設備>-apply.txt` |
| [bgp_verify.py](bgp_verify.py) | 核驗：鄰居 PfxRcd=1、對端 /32 來自 BGP、Loopback100 源 ping 5/5；最多 6 輪等收斂，原文寫 `work/<設備>-verify.txt` |
| [lab_baseline.py](lab_baseline.py) | `ACTION='backup'` 首次把乾淨配置存到 bootflash `hw-bgp-*.cfg`（已存在不覆蓋）；`'restore'` 用 `configure replace` 恢復並確認 BGP 為空 |
| [templates/](templates/) | Day03 模板（`bgp.j2` 改用 `bgp.router_id`） |
| [context/](context/) | 任務1 給定的 `homework_bgp` JSON |
| [work/](work/) | 規劃 JSON、cfg、下發回顯、核驗原文 |

## 執行方式（圖5 的五步）

```bash
cd part2_day08
source ~/aiops_vibe_coding_2026/02_data_and_config/.venv/bin/activate   # pynetbox 7.9.0
export NETBOX_TOKEN=<第08課 NetBox(18080) 的 Token>                     # Token 不寫進程式

python day08_01_read_netbox.py   # ① 讀取 NetBox，匯出 work/netbox_plan.json
python day08_02_apply.py         # ② APPLY_CONFIG = False：只預覽
python lab_baseline.py           # ③ 恢復基線
python day08_02_apply.py         # ④ APPLY_CONFIG = True：下發並核驗
python lab_baseline.py           # ⑤ 存證後再恢復基線
```
