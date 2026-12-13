"""Day07 任务1:读取 bgp_plan.xlsx,校验后生成 Ansible 内存清单。"""
from ipaddress import ip_address, ip_interface
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
PLAN_FILE = BASE_DIR / "bgp_plan.xlsx"

# 5张表及各自的列名（顺序也要一致）
SHEETS = {
    "devices": ["device", "platform", "username", "password"],
    "interfaces": ["device", "name", "address", "prefix_length",
                   "description", "enabled", "is_management"],
    "bgp": ["device", "local_as", "router_id"],
    "neighbors": ["device", "peer_ip", "remote_as"],
    "networks": ["device", "prefix", "prefix_length"],
}


def load_sheets(path=PLAN_FILE):
    """读取5张表,检查列名与顺序；每张表转成 list of dict。"""
    tables = {}
    for name, columns in SHEETS.items():
        try:
            df = pd.read_excel(path, sheet_name=name, dtype=str, keep_default_na=False)
        except ValueError:
            raise ValueError(f"缺少工作表: {name}") from None
        if list(df.columns) != columns:
            raise ValueError(f"{name} 列名或顺序不对: {list(df.columns)}，应为 {columns}")
        tables[name] = [{k: v.strip() for k, v in row.items()} for row in df.to_dict("records")]
    return tables


def check_bool(value, where):
    """true/false 文本转成 True/False;其他值报错。"""
    if value not in ("true", "false"):
        raise ValueError(f"{where} 只能填 true 或 false: {value!r}")
    return value == "true"


def check_ip(value, where):
    """检查 IPv4/IPv6 地址是否合法。"""
    try:
        ip_address(value)
    except ValueError:
        raise ValueError(f"{where} 地址不合法: {value!r}") from None


def check_prefix(address, length, where):
    """地址与前缀长度：要么都填、要么都空；都填时必须合法。"""
    if not address and not length:
        return
    if not address or not length:
        raise ValueError(f"{where} 地址与前缀长度必须同时填写或同时留空")
    try:
        ip_interface(f"{address}/{length}")
    except ValueError:
        raise ValueError(f"{where} 地址或前缀长度不合法: {address}/{length}") from None


def validate(tables):
    """校验②③④；任何一项不合格就 raise ValueError（此时还没有连接设备）。"""
    # ② devices 表里的设备名不能重复
    devices = [row["device"] for row in tables["devices"]]
    if len(devices) != len(set(devices)):
        raise ValueError(f"devices 表有重复设备: {devices}")

    # ② 其他4张表：device 必须存在，且同一张表不能有重复行
    unique_keys = {
        "interfaces": ("device", "name"),
        "bgp": ("device",),
        "neighbors": ("device", "peer_ip"),
        "networks": ("device", "prefix", "prefix_length"),
    }
    for sheet, key_columns in unique_keys.items():
        seen = set()
        for line, row in enumerate(tables[sheet], start=2):
            where = f"{sheet} 第{line}行"
            if row["device"] not in devices:
                raise ValueError(f"{where} 设备不在 devices 表: {row['device']}")
            key = tuple(row[col] for col in key_columns)
            if key in seen:
                raise ValueError(f"{where} 重复: {key}")
            seen.add(key)

    # ③ interfaces：true/false、地址与前缀
    for line, row in enumerate(tables["interfaces"], start=2):
        where = f"interfaces 第{line}行"
        check_bool(row["enabled"], f"{where} enabled")
        check_bool(row["is_management"], f"{where} is_management")
        check_prefix(row["address"], row["prefix_length"], where)

    # ③ bgp / neighbors / networks：AS 是数字，地址合法
    for line, row in enumerate(tables["bgp"], start=2):
        if not row["local_as"].isdigit():
            raise ValueError(f"bgp 第{line}行 local_as 必须是数字: {row['local_as']!r}")
        check_ip(row["router_id"], f"bgp 第{line}行 router_id")
    for line, row in enumerate(tables["neighbors"], start=2):
        check_ip(row["peer_ip"], f"neighbors 第{line}行 peer_ip")
        if not row["remote_as"].isdigit():
            raise ValueError(f"neighbors 第{line}行 remote_as 必须是数字: {row['remote_as']!r}")
    for line, row in enumerate(tables["networks"], start=2):
        if not row["prefix"]:
            raise ValueError(f"networks 第{line}行 prefix 不能为空")
        check_prefix(row["prefix"], row["prefix_length"], f"networks 第{line}行")

    # ④ 每台设备：BGP 一行、管理口唯一、启用、有 IP
    for device in devices:
        if not any(row["device"] == device for row in tables["bgp"]):
            raise ValueError(f"{device} 在 bgp 表没有数据")
        mgmt = [row for row in tables["interfaces"]
                if row["device"] == device and row["is_management"] == "true"]
        if len(mgmt) != 1:
            raise ValueError(f"{device} 的管理口必须正好 1 个，现在有 {len(mgmt)} 个")
        if mgmt[0]["enabled"] != "true" or not mgmt[0]["address"]:
            raise ValueError(f"{device} 的管理口 {mgmt[0]['name']} 必须启用且有 IP")


def read_plan(path=PLAN_FILE):
    """读表并校验；按设备整理成 {设备名: 该设备的全部数据}。"""
    tables = load_sheets(path)
    validate(tables)
    plans = {}
    for dev in tables["devices"]:
        name = dev["device"]
        plans[name] = {
            "device": dev,
            "interfaces": [row for row in tables["interfaces"] if row["device"] == name],
            "bgp": next(row for row in tables["bgp"] if row["device"] == name),
            "neighbors": [row for row in tables["neighbors"] if row["device"] == name],
            "networks": [row for row in tables["networks"] if row["device"] == name],
        }
    return plans


def interface_targets(rows):
    """接口表 → ios_interfaces 与 ios_l3_interfaces 的目标（管理口也要列入）。"""
    interfaces_target = []
    l3_target = []
    for row in rows:
        intf = {"name": row["name"], "enabled": row["enabled"] == "true"}
        if row["description"]:
            intf["description"] = row["description"]
        interfaces_target.append(intf)

        l3 = {"name": row["name"], "redirects": True, "unreachables": True,
              "ipv6_redirects": True, "ipv6_unreachables": True}
        if row["address"]:
            l3["ipv4"] = [{"address": f"{row['address']}/{row['prefix_length']}"}]
        l3_target.append(l3)
    return interfaces_target, l3_target


def bgp_targets(plan):
    """bgp/neighbors/networks 表 → ios_bgp_global 与 ios_bgp_address_family 的目标。"""
    bgp = plan["bgp"]
    bgp_target = {
        "as_number": bgp["local_as"],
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
                 "mask": str(ip_interface(f"0.0.0.0/{n['prefix_length']}").netmask)}
                for n in plan["networks"]
            ],
        }],
    }
    return bgp_target, af_target


def inventory(plans):
    """read_plan() 的结果 → ansible_runner 用的内存清单（不写任何文件）。"""
    hosts = {}
    for name, plan in plans.items():
        mgmt = next(row for row in plan["interfaces"] if row["is_management"] == "true")
        interfaces_target, l3_target = interface_targets(plan["interfaces"])
        bgp_target, af_target = bgp_targets(plan)
        hosts[name] = {
            "ansible_host": mgmt["address"],
            "mgmt_interface": mgmt["name"],
            "ansible_user": plan["device"]["username"],
            "ansible_password": plan["device"]["password"],
            "ansible_connection": "ansible.netcommon.network_cli",
            "ansible_network_os": plan["device"]["platform"],
            "interfaces_target": interfaces_target,
            "l3_target": l3_target,
            "bgp_target": bgp_target,
            "af_target": af_target,
        }
    return {"all": {"hosts": hosts}}


def print_summary(plans):
    """打印设备摘要（不打印用户名和密码）。"""
    print(f"{'Device':<10}{'Management':<14}{'Interfaces':<12}{'Neighbors':<11}Networks")
    for name, plan in plans.items():
        mgmt = next(row for row in plan["interfaces"] if row["is_management"] == "true")
        print(f"{name:<10}{mgmt['address']:<14}{len(plan['interfaces']):<12}"
              f"{len(plan['neighbors']):<11}{len(plan['networks'])}")


if __name__ == "__main__":
    print_summary(read_plan())
