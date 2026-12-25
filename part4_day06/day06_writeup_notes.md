# 2026 年 12 月 24 日 · 网络观测排障 第 6 天作業 — 報告素材

> 截圖都在 `part4_day06/jpg/`，下面每段標出對應的檔名（可點開）。時間皆為本地時間（UTC+8），Kibana 顯示同一時區。

---

## 任務 1 · 配置雙點 NetFlow v9 採集並完成治理前非標準端口審計

### 環境（題目 PDF 第2–3頁，不作考點）

- 拓撲：lesson16-trex（eth1 172.16.1.1）→ R1 Gi2 → R1 Gi3 → R2 Gi3 → R2 Loopback1 10.2.1.1/24
- 導出源固定 GigabitEthernet1：R1 = 10.1.1.1、R2 = 10.1.1.2；採集器 10.1.1.26:2055（Elastic Fleet NetFlow，索引 `logs-netflow*`，Kibana 15617）
- 採樣點：R1 Gi2 input、R2 Gi3 input（monitor `hw04-monitor`，配置照題目 PDF 第3–5頁）

### 代碼 · probe_ports.py（題目 PDF 第5頁）

從 lesson16-trex 向 10.2.1.1 發 5 輪 80 / 8080 / 23 TCP 探測（socket timeout 0.8 s）。檔案：`part4_day06/probe_ports.py`。

```
docker cp probe_ports.py lesson16-trex:/tmp/probe_ports.py
docker exec lesson16-trex python3 /tmp/probe_ports.py
```

### 發包前確認靜態路由（題目 PDF 第6頁「要求」）

```
R1# show ip route 10.2.1.1
```

截圖：[task1_r1_show_ip_route.png](jpg/task1_r1_show_ip_route.png)

說明：`Known via "static"`，下一跳 172.16.12.2（R2 Gi3），去往 10.2.1.0/24 的靜態路由已生效。

### 第一輪探測（22:08:55–22:08:58）

截圖：[task1_probe_run.png](jpg/task1_probe_run.png)

說明：80 / 8080 為 ConnectionRefusedError（R2 無該服務，回 RST，但 SYN 已穿過 R1、R2）；23 為 CONNECTED（R2 VTY 接受 telnet）。

### 結果 1 · 治理前雙點審計截圖（題目 PDF 第6–7頁）

Kibana Discover，資料檢視 `logs-netflow*`，時間 Last 1 hour，欄位 observer.ip、source.ip、destination.ip、destination.port、network.packets、network.bytes：

```
destination.ip: "10.2.1.1" and destination.port: (23 or 80 or 8080)
```

截圖：[task1_kibana_dual_audit.png](jpg/task1_kibana_dual_audit.png)

| 導出設備     | observer.ip | 23                        | 80   | 8080 | 截圖                                                          |
| ------------ | ----------- | ------------------------- | ---- | ---- | ------------------------------------------------------------- |
| R1（Gi2 in） | 10.1.1.1    | 5 條（每條 5 包 / 220 B） | 5 條 | 5 條 | [task1_kibana_dual_audit.png](jpg/task1_kibana_dual_audit.png) |
| R2（Gi3 in） | 10.1.1.2    | 5 條（每條 5 包 / 220 B） | 5 條 | 5 條 | [task1_kibana_dual_audit.png](jpg/task1_kibana_dual_audit.png) |

共 30 documents，時間 22:09:02–22:09:04，源 IP 172.16.1.1。R1 與 R2 兩側同時審計出非白名單 TCP/23 違規流；23 每條 5 包 / 220 B 表示 telnet 完成了握手，80 / 8080 每條僅 1 包 / 60 B（只有 SYN 即被拒）。

---

## 任務 2 · 在 R1 出接口掛封禁 ACL 並完成治理後三重合證

### ACL 配置（題目 PDF 第8頁，必須掛在 GigabitEthernet3 out）

```
configure terminal
ip access-list extended BLOCK-NONSTD-OUT
 10 deny tcp any host 10.2.1.1 eq 23
 20 permit tcp any host 10.2.1.1 eq 80
 30 permit tcp any host 10.2.1.1 eq 8080
 40 permit ip any any
exit
interface GigabitEthernet3
 ip access-group BLOCK-NONSTD-OUT out
exit
end
show access-lists BLOCK-NONSTD-OUT
```

截圖：[task2_acl_before.png](jpg/task2_acl_before.png)

說明：發包前四條規則均無命中計數（基準 0）。掛 Gi3 out 而非 Gi2 in：R1 的 NetFlow 在 Gi2 入向先採樣，ACL 在 Gi3 出向才丟棄，R1 仍能記錄違規流；若掛 Gi2 in，報文在採樣前即被丟，無法證偽。

### 第二輪探測（22:35:06–22:35:09，與第一輪間隔 > 65 秒）

截圖：[task2_probe_run.png](jpg/task2_probe_run.png)

說明：80 / 8080 仍為 ConnectionRefusedError（放行到達 R2）；23 變為 OSError（R1 ACL 丟棄並回 ICMP administratively prohibited）。

### 結果 1 · 治理後雙點對照截圖（題目 PDF 第9頁）

同一 KQL，時間窗固定 1 分鐘 22:35:00 → 22:36:00（只含第二輪）：

```
destination.ip: "10.2.1.1" and destination.port: (23 or 80 or 8080)
```

截圖：[task2_kibana_after.png](jpg/task2_kibana_after.png)

| 導出設備     | observer.ip | 23          | 80   | 8080 | 截圖                                                |
| ------------ | ----------- | ----------- | ---- | ---- | --------------------------------------------------- |
| R1（Gi2 in） | 10.1.1.1    | 5 條        | 5 條 | 5 條 | [task2_kibana_after.png](jpg/task2_kibana_after.png) |
| R2（Gi3 in） | 10.1.1.2    | **0** | 5 條 | 5 條 | [task2_kibana_after.png](jpg/task2_kibana_after.png) |

共 25 documents（R1 15 + R2 10），每條 1 包 / 60 B。

補充（可選）：兩輪同框總覽 22:09 → 22:35，左柱 30 條為治理前、右柱 25 條為治理後：[task2_kibana_overview_optional.png](jpg/task2_kibana_overview_optional.png)

### 結果 2 · R1 ACL 命中計數截圖（題目 PDF 第9頁）

```
R1# show access-lists BLOCK-NONSTD-OUT
```

截圖：[task2_acl_after.png](jpg/task2_acl_after.png)

| ACL 規則                                | 發包前 | 發包後    | 截圖                                                                                             |
| --------------------------------------- | ------ | --------- | ------------------------------------------------------------------------------------------------ |
| 10 deny tcp any host 10.2.1.1 eq telnet | 0      | 5 matches | [task2_acl_before.png](jpg/task2_acl_before.png) → [task2_acl_after.png](jpg/task2_acl_after.png) |
| 20 permit tcp any host 10.2.1.1 eq www  | 0      | 5 matches | [task2_acl_before.png](jpg/task2_acl_before.png) → [task2_acl_after.png](jpg/task2_acl_after.png) |
| 30 permit tcp any host 10.2.1.1 eq 8080 | 0      | 5 matches | [task2_acl_before.png](jpg/task2_acl_before.png) → [task2_acl_after.png](jpg/task2_acl_after.png) |
| 40 permit ip any any                    | 0      | 0         | [task2_acl_after.png](jpg/task2_acl_after.png)                                                    |

### 三重合證（一句話）

治理後 R1（Gi2 in）仍採到 TCP/23，證明違規流確實到達 R1；R2（Gi3 in）只採到 80 / 8080、23 為 0，證明違規流未被轉發；R1 ACL 的 deny telnet 命中數由 0 增至 5，證明正是 Gi3 出向的 BLOCK-NONSTD-OUT 將其攔截，三者互相印證。實驗結束後已撤除 ACL。

### 撤除 ACL（題目 PDF 第10頁）

```
configure terminal
interface GigabitEthernet3
 no ip access-group BLOCK-NONSTD-OUT out
exit
no ip access-list extended BLOCK-NONSTD-OUT
end
show access-lists BLOCK-NONSTD-OUT
show running-config interface GigabitEthernet3
```

截圖：[task2_acl_removed.png](jpg/task2_acl_removed.png)

說明：`show access-lists` 已無輸出，Gi3 配置中不再有 `ip access-group`，已恢復治理前狀態。
