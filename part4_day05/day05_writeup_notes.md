# 2026 年 12 月 23 日 · 网络观测排障 第 5 天作業 — 報告素材

> 截圖都在 `part4_day05/jpg/`，下面每段標出對應的檔名。

---

## 任務 1 · 搭建雙機 OSPF 與日誌審計環境並製造故障與恢復

### 代碼

本題無新增代碼：基線設定直接刷入 C8Kv1（R1，10.1.1.1）與 C8Kv2（R2，10.1.1.2），故障與恢復以**兩次手動獨立 SSH** 完成（從課程 Linux 192.168.1.133 登入，設備看到的來源 IP 為 10.1.1.254）。

第一次 SSH（C8Kv2，致障後立即退出）：

```
configure terminal
router ospf 1
 passive-interface GigabitEthernet3
end
exit
```

截圖：[task1_ssh1_fault_c8kv2.png](jpg/task1_ssh1_fault_c8kv2.png)

第二次 SSH（C8Kv2，恢復後退出）：

```
configure terminal
router ospf 1
 no passive-interface GigabitEthernet3
end
exit
```

截圖：[task1_ssh2_recover_c8kv2.png](jpg/task1_ssh2_recover_c8kv2.png)

### 時間記錄

| 時間記錄[時間記錄]()事件                                         | 設備  | 北京時間（設備 GMT+8） | UTC（ES @timestamp） | 截圖                                                                            |
| --------------------------------------------------------------- | ----- | ---------------------- | -------------------- | ------------------------------------------------------------------------------- |
| 故障前確認 OSPF FULL                                            | C8Kv1 | 12:05:36               | 04:05:36             | [task1_result1_a_before_full.png](jpg/task1_result1_a_before_full.png)           |
| 第一次 SSH 登入（admin，來源 10.1.1.254）                       | C8Kv2 | 12:07:26               | 04:07:26             | [task1_ssh1_fault_c8kv2.png](jpg/task1_ssh1_fault_c8kv2.png)                     |
| 輸入 `router ospf 1` / `passive-interface GigabitEthernet3` | C8Kv2 | 12:07:33               | 04:07:33             | [task1_ssh1_fault_c8kv2.png](jpg/task1_ssh1_fault_c8kv2.png)                     |
| 第一次 SSH 登出                                                 | C8Kv2 | 12:07:34               | 04:07:34             | [task1_ssh1_fault_c8kv2.png](jpg/task1_ssh1_fault_c8kv2.png)                     |
| R1 告警：Nbr 2.2.2.2 FULL to DOWN（Dead timer expired）         | C8Kv1 | 12:08:09               | 04:08:09             | [task1_result1_b_after_down_empty.png](jpg/task1_result1_b_after_down_empty.png) |
| 確認 R1 鄰居清單為空                                            | C8Kv1 | 12:09:15               | 04:09:15             | [task1_result1_b_after_down_empty.png](jpg/task1_result1_b_after_down_empty.png) |
| 第二次 SSH 登入                                                 | C8Kv2 | 12:10:21               | 04:10:21             | [task1_ssh2_recover_c8kv2.png](jpg/task1_ssh2_recover_c8kv2.png)                 |
| 輸入 `no passive-interface GigabitEthernet3`                  | C8Kv2 | 12:10:31               | 04:10:31             | [task1_ssh2_recover_c8kv2.png](jpg/task1_ssh2_recover_c8kv2.png)                 |
| R1 恢復：Nbr 2.2.2.2 LOADING to FULL                            | C8Kv1 | 12:10:31               | 04:10:31             | [task1_result1_c_recovered_full.png](jpg/task1_result1_c_recovered_full.png)     |
| 第二次 SSH 登出                                                 | C8Kv2 | 12:10:33               | 04:10:33             | [task1_ssh2_recover_c8kv2.png](jpg/task1_ssh2_recover_c8kv2.png)                 |
| 恢復後確認 OSPF FULL                                            | C8Kv1 | 12:11:13               | 04:11:13             | [task1_result1_c_recovered_full.png](jpg/task1_result1_c_recovered_full.png)     |

R2 敲致障命令（12:07:33）到 R1 告警（12:08:09）相差 36 秒，即 OSPF 40 秒 Dead Timer 造成的告警滯後。

### 結果 1 · 故障與恢復記錄截圖

1. 故障前 FULL：[task1_result1_a_before_full.png](jpg/task1_result1_a_before_full.png)
2. 第一次 SSH 致障：[task1_ssh1_fault_c8kv2.png](jpg/task1_ssh1_fault_c8kv2.png)
3. 掉線（ADJCHG FULL to DOWN + 鄰居清單為空）：[task1_result1_b_after_down_empty.png](jpg/task1_result1_b_after_down_empty.png)
4. 第二次 SSH 恢復：[task1_ssh2_recover_c8kv2.png](jpg/task1_ssh2_recover_c8kv2.png)
5. 恢復後 FULL：[task1_result1_c_recovered_full.png](jpg/task1_result1_c_recovered_full.png)

---

## 任務 2 · 按五步證據鏈在 Kibana 與 R2 終端完成跨設備追查

Kibana：`https://192.168.1.133:5601`，資料檢視 `logs-cisco_ios.log-lesson15`，表格欄位加入 `log.syslog.hostname`、`cisco.ios.mnemonic`、`message`。

### 第 1 步 · 找到告警和對端（Kibana，Last 1 hour）

```
log.syslog.hostname: C8Kv1* and cisco.ios.mnemonic: "ADJCHG" and message: "from FULL to DOWN"
```

截圖：[task2_step1_r1_full_to_down.png](jpg/task2_step1_r1_full_to_down.png)

關聯：R1（C8Kv1）於 12:08:09 報告鄰居 Nbr 2.2.2.2 在 GigabitEthernet3 上 FULL to DOWN（Dead timer expired）。2.2.2.2 是 C8Kv2 的 Router ID，因此轉向 R2（C8Kv2）追查。

### 第 2 步 · 找到候選 SSH 會話（Kibana，12:06:00–12:08:30）

```
log.syslog.hostname: C8Kv2* and cisco.ios.mnemonic: ("SSH2_USERAUTH" or "SSH2_CLOSE")
```

截圖：[task2_step2_r2_ssh_session.png](jpg/task2_step2_r2_ssh_session.png)

關聯：從告警時刻往前倒推的時間窗內，R2 只有一個 SSH 會話：帳號 admin、來源 10.1.1.254、tty 0，12:07:26 登入、12:07:34 斷線；斷線後約 35 秒 R1 即掉線，符合 40 秒 Dead Timer，鎖定此會話為候選。

### 第 3 步 · 查該會話修改了什麼（Kibana，同第 2 步時間窗，時間升序）

```
log.syslog.hostname: C8Kv2* and cisco.ios.mnemonic: ("CFGLOG_LOGGEDCMD" or "CONFIG_I")
```

截圖：[task2_step3a_r2_cfglog_fault_window.png](jpg/task2_step3a_r2_cfglog_fault_window.png)（12:06:00–12:08:30）、[task2_step3b_r2_cfglog_fault_and_recover.png](jpg/task2_step3b_r2_cfglog_fault_and_recover.png)（延長至 12:11:00 對照）

關聯：12:07:33 admin 從 vty0（10.1.1.254）輸入 `router ospf 1` → `passive-interface GigabitEthernet3`，落在第 2 步會話的登入與斷線之間，為致障命令；延長時間窗可見 12:10:31 第二個會話輸入帶 no 的 `no passive-interface GigabitEthernet3`，為恢復命令。

### 第 4 步 · 用設備審計確認歸屬（C8Kv2 終端）

```
show archive log config all
```

截圖：[task2_step4_r2_archive_log.png](jpg/task2_step4_r2_archive_log.png)

關聯：sess 2（admin@vty0）連續記錄 `router ospf 1`、`passive-interface GigabitEthernet3`，與第 2 步 SSH 會話、第 3 步 CFGLOG 記錄一一對應，設備本機審計與 Kibana 日誌互證；sess 3 為另一獨立會話，執行 `no passive-interface GigabitEthernet3` 恢復。（sess 1 為刷入基線設定的會話。）

### 第 5 步 · 確認同一鄰居恢復（Kibana，12:10:00–12:11:00）

```
log.syslog.hostname: C8Kv1* and cisco.ios.mnemonic: "ADJCHG" and message: "2.2.2.2" and message: "to FULL"
```

截圖：[task2_step5_r1_to_full.png](jpg/task2_step5_r1_to_full.png)

關聯：R1（C8Kv1）於 12:10:31 報告同一鄰居 Nbr 2.2.2.2 在 GigabitEthernet3 上 LOADING to FULL，與第 4 步 sess 3 的恢復命令同一秒，故障閉環。

### 五要素總結

來源管理機 **10.1.1.254** 上的帳號 **admin**，於 12:07:26 SSH 登入 **R2（C8Kv2，10.1.1.2）**，12:07:33 執行 **`router ospf 1` → `passive-interface GigabitEthernet3`** 致障；約 36 秒後 R1 於 12:08:09 因 Dead timer 到期報告鄰居 2.2.2.2 FULL to DOWN；第二個獨立會話於 12:10:31 執行 `no passive-interface GigabitEthernet3`，**R1 於 12:10:31 恢復 FULL**。
