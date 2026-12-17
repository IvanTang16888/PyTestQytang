# PART3 第2天作業：API 系統聯動（ASA REST API 建立對象與 ACL）

環境：`~/aiops_vibe_coding_2026/03_api_integration/.venv`（requests）

| 檔案 | 說明 |
|---|---|
| `day02_01_acl.py` | 任務2：用同一個 Requests Session 依序 ① POST `/api/tokenservices` 取得 X-Auth-Token ② POST `/api/objects/networkobjects` 建立主機對象 H15_WEB（192.168.15.20） ③ POST `/api/access/in/outside/rules` 建立 permit 172.16.1.1 → object H15_WEB tcp/443 |
| `day02_spec_images/` | 題目 PDF 與文字版 |

任務1 預配（QYTASA，`ssh admin@10.1.1.10`，密碼與 enable 密碼都是 `Cisc0Net.com!`；重新部署後要再做一次）：

```
configure terminal
interface GigabitEthernet0/0
 nameif outside
 security-level 0
 ip address 172.16.1.10 255.255.255.0
 no shutdown
exit
interface GigabitEthernet0/0.15
 vlan 15
 nameif inside
 security-level 100
 ip address 192.168.15.1 255.255.255.0
 no shutdown
exit
rest-api image boot:/asa-restapi-7161155-lfbff-k8.SPA
http server enable
http 10.1.1.0 255.255.255.0 management
aaa authentication http console LOCAL
rest-api agent
end
```

核對：`show nameif`（outside 0 / inside 100 / management 100）、`show rest-api agent`（enabled）。

執行（只跑一次；重跑前先依題目第8頁刪除規則與對象）：

```bash
cd ~/ai-coding-day01/part3_day02
source ~/aiops_vibe_coding_2026/03_api_integration/.venv/bin/activate
python day02_01_acl.py    # ① 204  ② 201  ③ 201
```

ASA 核對（2026-12-17 實際結果，ACL 名稱由 ASA 自動取為 `outside_access_in`）：

```
object network H15_WEB
 host 192.168.15.20
access-list outside_access_in extended permit tcp host 172.16.1.1 object H15_WEB eq https
access-group outside_access_in in interface outside
```
