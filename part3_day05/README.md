# PART3 第5天作業：NETCONF 與 RESTCONF 修改同一份 C8Kv1 Syslog 配置

三支程式，改的都是 C8Kv1（10.1.1.1）的 running 配置 `native/logging`。

| 檔案 | 協定 | 說明 |
|---|---|---|
| `day05_01_syslog.py` | NETCONF（ncclient，SSH 830） | `edit_config(target="running")` 合併寫入 `logging host 192.0.2.50` 與 `logging trap warnings`，再 `get_config` subtree 讀回 logging 核對。提供 `connect()`、`read_logging()` 給任務3重用 |
| `day05_02_severity.py` | RESTCONF（requests，HTTPS 443） | 先 `GET …/Cisco-IOS-XE-native:native/logging` 核對伺服器，再 `PUT …/logging/trap/severity`，請求體只有 `{"Cisco-IOS-XE-native:severity": "notifications"}`，回 204 |
| `day05_03_readback.py` | NETCONF | 匯入任務1的 `connect`、`read_logging`，只讀不寫；伺服器缺失或等級不是 notifications / 5 就報錯退出 |
| `day05_spec_images/` | — | 題目 PDF 與文字版 |

設備帳密從環境變數 `NET_DEVICE_USER`、`NET_DEVICE_PASSWORD` 讀取，程式中不含密碼。

## 實驗準備（C8Kv1）

```
configure terminal
ip http secure-server
ip http authentication local
restconf
netconf-yang
end
```

等 `show platform software yang-management process | include ncsshd` 顯示 `Running` 再執行腳本。

## 驗證（2026-12-20，C8Kv1 `show running-config | include ^logging`）

| 步驟 | trap 等級 | 日誌伺服器 |
|---|---|---|
| 任務1 之後 | warnings（4） | 192.0.2.50 |
| 任務2 之後（PUT 204） | notifications（5） | 192.0.2.50（保留） |
| 任務3 讀回 | notifications（5） | 192.0.2.50 |

## 踩坑

`edit_config` 直接傳 XML 字串時，最外層 `<config>` 必須帶 NETCONF 命名空間
`xmlns="urn:ietf:params:xml:ns:netconf:base:1.0"`，否則設備回 `unknown-element`（`bad-element: config`）。
