# ============================================================
# 第二部分 Day07 任務 1：Excel 統一管理設備與目標配置（學習版，執行結果與 excel_plan.py 相同）
#
# bgp_plan.xlsx（5 張表，唯一資料來源）
#   → load_sheets()  讀表 + ① 列名與順序
#   → validate()     ② device 存在不重複  ③ true/false、IP、前綴  ④ 管理口唯一、啟用、有 IP
#   → read_plan()    按設備整理：{'C8Kv1': {...}, 'C8Kv2': {...}}
#   → inventory()    產生 ansible_runner 用的記憶體清單（不寫 hosts.yaml、不寫 group_vars）
#
# 任何一項不合格 → raise ValueError，此時還沒有連線任何設備
# 直接執行 python excel_plan_commented.py → 印出設備摘要（不印帳號密碼）
# ============================================================

from ipaddress import ip_address, ip_interface   # 內建模組：檢查 IP、/32 → 255.255.255.255
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent        # 這支 .py 所在的資料夾，從哪裡執行都找得到 Excel
PLAN_FILE = BASE_DIR / "bgp_plan.xlsx"

# 5 張表的正確列名（順序也要一樣）→ 就是規格，也是 ① 的檢查依據
SHEETS = {
    "devices": ["device", "platform", "username", "password"],
    "interfaces": ["device", "name", "address", "prefix_length",
                   "description", "enabled", "is_management"],
    "bgp": ["device", "local_as", "router_id"],
    "neighbors": ["device", "peer_ip", "remote_as"],
    "networks": ["device", "prefix", "prefix_length"],
}


# ① 讀 5 張表，檢查列名與順序；每張表轉成 list of dict
# 例：tables['bgp'] = [{'device': 'C8Kv1', 'local_as': '65001', 'router_id': '10.101.1.1'}, ...]
def load_sheets(path=PLAN_FILE):
    tables = {}
    for name, columns in SHEETS.items():
        try:
            # dtype=str：這份 Excel 每格都是文字（連 true、24 也是）→ 全部當文字讀
            # keep_default_na=False：空白格讀成 ''，不要變成 NaN（Gi2 的 address 是空白）
            df = pd.read_excel(path, sheet_name=name, dtype=str, keep_default_na=False)
        except ValueError:                             # 找不到工作表時 pandas 丟 ValueError
            raise ValueError(f"缺少工作表: {name}") from None   # from None：只留中文訊息
        if list(df.columns) != columns:
            raise ValueError(f"{name} 列名或顺序不对: {list(df.columns)}，应为 {columns}")
        # 每一列 → 一個 dict，順便去掉前後空白
        tables[name] = [{k: v.strip() for k, v in row.items()} for row in df.to_dict("records")]
    return tables


# ---------- 3 個小檢查函式：where 是「哪張表第幾行」，讓錯誤訊息直接指到 Excel 的位置 ----------

# 'true' → True；'yes' → ValueError: interfaces 第3行 enabled 只能填 true 或 false: 'yes'
def check_bool(value, where):
    if value not in ("true", "false"):
        raise ValueError(f"{where} 只能填 true 或 false: {value!r}")   # !r：加引號印出，看得到空白
    return value == "true"


# '172.16.2.2' → 通過；'10.1.1.300' → ValueError: ... 地址不合法
def check_ip(value, where):
    try:
        ip_address(value)
    except ValueError:
        raise ValueError(f"{where} 地址不合法: {value!r}") from None


# 地址與前綴長度：要麼都填、要麼都空（Gi2 兩個都空 = 合法）
# ('10.1.1.1', '') → 只填一半 → 報錯；('10.1.1.1', '33') → 不合法 → 報錯
def check_prefix(address, length, where):
    if not address and not length:
        return
    if not address or not length:
        raise ValueError(f"{where} 地址与前缀长度必须同时填写或同时留空")
    try:
        ip_interface(f"{address}/{length}")
    except ValueError:
        raise ValueError(f"{where} 地址或前缀长度不合法: {address}/{length}") from None


# ②③④ 檢查；任何一項不合格就 raise ValueError
def validate(tables):
    # ② devices 表的設備名不能重複：set 會去重複，長度變短就是有重複
    devices = [row["device"] for row in tables["devices"]]             # ['C8Kv1', 'C8Kv2']
    if len(devices) != len(set(devices)):
        raise ValueError(f"devices 表有重复设备: {devices}")

    # ② 其他 4 張表：device 必須存在；用哪幾欄判斷「同一列」
    unique_keys = {
        "interfaces": ("device", "name"),                  # 同一台的同一個介面只能一列
        "bgp": ("device",),                                # 每台只能一列 BGP
        "neighbors": ("device", "peer_ip"),
        "networks": ("device", "prefix", "prefix_length"),
    }
    for sheet, key_columns in unique_keys.items():
        seen = set()                                       # 看過的組合
        # start=2：Excel 第 1 列是欄名 → 錯誤訊息的行號就是 Excel 的列號
        for line, row in enumerate(tables[sheet], start=2):
            where = f"{sheet} 第{line}行"
            if row["device"] not in devices:               # 例：neighbors 寫了 C8Kv3
                raise ValueError(f"{where} 设备不在 devices 表: {row['device']}")
            key = tuple(row[col] for col in key_columns)   # ('C8Kv1', 'GigabitEthernet3')
            if key in seen:
                raise ValueError(f"{where} 重复: {key}")
            seen.add(key)

    # ③ interfaces：enabled / is_management 只能 true、false；地址 + 前綴要合法
    for line, row in enumerate(tables["interfaces"], start=2):
        where = f"interfaces 第{line}行"
        check_bool(row["enabled"], f"{where} enabled")
        check_bool(row["is_management"], f"{where} is_management")
        check_prefix(row["address"], row["prefix_length"], where)

    # ③ bgp / neighbors / networks：AS 是數字、IP 合法
    for line, row in enumerate(tables["bgp"], start=2):
        if not row["local_as"].isdigit():                  # 'AS65001' → 報錯
            raise ValueError(f"bgp 第{line}行 local_as 必须是数字: {row['local_as']!r}")
        check_ip(row["router_id"], f"bgp 第{line}行 router_id")
    for line, row in enumerate(tables["neighbors"], start=2):
        check_ip(row["peer_ip"], f"neighbors 第{line}行 peer_ip")
        if not row["remote_as"].isdigit():
            raise ValueError(f"neighbors 第{line}行 remote_as 必须是数字: {row['remote_as']!r}")
    for line, row in enumerate(tables["networks"], start=2):
        if not row["prefix"]:                              # 宣告前綴不能空白（跟介面不同）
            raise ValueError(f"networks 第{line}行 prefix 不能为空")
        check_prefix(row["prefix"], row["prefix_length"], f"networks 第{line}行")

    # ④ 每台設備：有 BGP 資料、管理口剛好 1 個、已啟用、有 IP（ansible_host 就靠它）
    for device in devices:
        if not any(row["device"] == device for row in tables["bgp"]):
            raise ValueError(f"{device} 在 bgp 表没有数据")
        mgmt = [row for row in tables["interfaces"]
                if row["device"] == device and row["is_management"] == "true"]
        if len(mgmt) != 1:
            raise ValueError(f"{device} 的管理口必须正好 1 个，现在有 {len(mgmt)} 个")
        if mgmt[0]["enabled"] != "true" or not mgmt[0]["address"]:
            raise ValueError(f"{device} 的管理口 {mgmt[0]['name']} 必须启用且有 IP")


# 讀表 + 檢查，再按設備整理（align_runner.py 呼叫的就是這個）
# plans['C8Kv1'] = {'device': {...}, 'interfaces': [4 列], 'bgp': {...}, 'neighbors': [1 列], 'networks': [1 列]}
def read_plan(path=PLAN_FILE):
    tables = load_sheets(path)
    validate(tables)                                       # 不合格就在這裡停，下面不會執行
    plans = {}
    for dev in tables["devices"]:
        name = dev["device"]
        plans[name] = {
            "device": dev,
            "interfaces": [row for row in tables["interfaces"] if row["device"] == name],
            "bgp": next(row for row in tables["bgp"] if row["device"] == name),  # 只有 1 列 → next()
            "neighbors": [row for row in tables["neighbors"] if row["device"] == name],
            "networks": [row for row in tables["networks"] if row["device"] == name],
        }
    return plans


# 介面表 → 2 個目標（管理口 Gi1 也要列入，否則 overridden 會把它當多餘設定拿掉）
# interfaces_target：{'name': 'GigabitEthernet3', 'enabled': True, 'description': 'EBGP-TO-C8Kv2'}
# l3_target：        {'name': 'GigabitEthernet3', ..., 'ipv4': [{'address': '172.16.2.1/24'}]}
def interface_targets(rows):
    interfaces_target = []
    l3_target = []
    for row in rows:
        intf = {"name": row["name"], "enabled": row["enabled"] == "true"}   # 'true' → True
        if row["description"]:                            # 空白就不放 → overridden 會清掉現場描述
            intf["description"] = row["description"]
        interfaces_target.append(intf)

        # redirects / unreachables 4 個都明確寫 True（= IOS 預設）
        # 不寫的話，cisco.ios 11.4.1 的 overridden 會主動下 no ip redirects…，
        # 連管理口 Gi1 也有待執行命令 → 管理口保護每次都觸發
        l3 = {"name": row["name"], "redirects": True, "unreachables": True,
              "ipv6_redirects": True, "ipv6_unreachables": True}
        if row["address"]:                                # 沒 IP 的介面也要 append → overridden 拿掉現場 IP
            l3["ipv4"] = [{"address": f"{row['address']}/{row['prefix_length']}"}]
        l3_target.append(l3)
    return interfaces_target, l3_target


# bgp / neighbors / networks 表 → 2 個目標
# bgp_target ≈ router bgp 65001 / bgp router-id 10.101.1.1 / neighbor 172.16.2.2 remote-as 65002
# af_target  ≈ address-family ipv4 / neighbor 172.16.2.2 activate / network 10.101.1.1 mask 255.255.255.255
def bgp_targets(plan):
    bgp = plan["bgp"]
    bgp_target = {
        "as_number": bgp["local_as"],
        # log_neighbor_changes=True：建立 router bgp 時 IOS-XE 會自動加這行；
        # 不寫的話第 2 次對齊會下 no bgp log-neighbor-changes → changed 不會是 0
        "bgp": {"router_id": {"address": bgp["router_id"]}, "log_neighbor_changes": True},
        "neighbors": [
            {"neighbor_address": n["peer_ip"], "remote_as": n["remote_as"]}
            for n in plan["neighbors"]
        ],
    }
    af_target = {
        "as_number": bgp["local_as"],
        "address_family": [{
            "afi": "ipv4",
            "neighbors": [
                {"neighbor_address": n["peer_ip"], "activate": True}
                for n in plan["neighbors"]
            ],
            "networks": [
                {"address": n["prefix"],
                 # IOS 的 network 要寫遮罩：32 → 255.255.255.255、24 → 255.255.255.0
                 "mask": str(ip_interface(f"0.0.0.0/{n['prefix_length']}").netmask)}
                for n in plan["networks"]
            ],
        }],
    }
    return bgp_target, af_target


# read_plan() 的結果 → ansible_runner 的 inventory 字典（只在記憶體，不寫檔）
# 格式跟 hosts.yaml 一樣：{'all': {'hosts': {'C8Kv1': {...}, 'C8Kv2': {...}}}}
def inventory(plans):
    hosts = {}
    for name, plan in plans.items():
        mgmt = next(row for row in plan["interfaces"] if row["is_management"] == "true")
        interfaces_target, l3_target = interface_targets(plan["interfaces"])
        bgp_target, af_target = bgp_targets(plan)
        hosts[name] = {
            "ansible_host": mgmt["address"],                   # 10.1.1.1（來自管理口那一列）
            "mgmt_interface": mgmt["name"],                    # GigabitEthernet1（playbook ② 管理口保護用）
            "ansible_user": plan["device"]["username"],        # 帳密也只寫在 Excel
            "ansible_password": plan["device"]["password"],
            "ansible_connection": "ansible.netcommon.network_cli",
            "ansible_network_os": plan["device"]["platform"],  # cisco.ios.ios
            "interfaces_target": interfaces_target,            # playbook：config: "{{ interfaces_target }}"
            "l3_target": l3_target,
            "bgp_target": bgp_target,
            "af_target": af_target,
        }
    return {"all": {"hosts": hosts}}


# 任務 1 結果1：設備摘要（不印帳號密碼）
# Device    Management    Interfaces  Neighbors  Networks
# C8Kv1     10.1.1.1      4           1          1
def print_summary(plans):
    print(f"{'Device':<10}{'Management':<14}{'Interfaces':<12}{'Neighbors':<11}Networks")  # :<10 靠左佔 10 格
    for name, plan in plans.items():
        mgmt = next(row for row in plan["interfaces"] if row["is_management"] == "true")
        print(f"{name:<10}{mgmt['address']:<14}{len(plan['interfaces']):<12}"
              f"{len(plan['neighbors']):<11}{len(plan['networks'])}")


# 只有直接執行才印摘要；被 import 時（align_runner.py）不會印
if __name__ == "__main__":
    print_summary(read_plan())
