"""BGP 业务核验（只读）：邻居、对端/32路由、源地址 ping；原文保存到 work/。"""
import re
from ipaddress import ip_interface
from pathlib import Path

from netmiko import ConnectHandler

WORK_DIR = Path(__file__).resolve().parent / "work"


def find_peer(plans, peer_ip):
    """用邻居 IP 在 Excel 里找出对端设备名。"""
    for name, plan in plans.items():
        if any(row["address"] == peer_ip for row in plan["interfaces"]):
            return name
    raise ValueError(f"Excel 中找不到接口地址为 {peer_ip} 的设备")


def verify_device(name, plans):
    """核验一台设备；返回 (是否全部正常, 结论文字)。"""
    plan = plans[name]
    mgmt = next(row for row in plan["interfaces"] if row["is_management"] == "true")
    own = plan["networks"][0]["prefix"]
    source = next(row["name"] for row in plan["interfaces"] if row["address"] == own)

    problems = []
    raw = []
    with ConnectHandler(device_type="cisco_ios", host=mgmt["address"],
                        username=plan["device"]["username"],
                        password=plan["device"]["password"]) as conn:
        def run(cmd):
            out = conn.send_command(cmd, read_timeout=30)
            raw.append(f"{name}# {cmd}\n{out}\n")
            return out

        neighbor_ok = route_ok = True
        ping_text = ""
        for nb in plan["neighbors"]:
            if "Established" not in run(f"show ip bgp neighbors {nb['peer_ip']} | include BGP state"):
                neighbor_ok = False
            for net in plans[find_peer(plans, nb["peer_ip"])]["networks"]:
                mask = ip_interface(f"0.0.0.0/{net['prefix_length']}").netmask
                route = run(f"show ip route {net['prefix']} {mask}")
                if 'Known via "bgp' not in route or nb["peer_ip"] not in route:
                    route_ok = False
                ping = run(f"ping {net['prefix']} repeat 5 source {source}")
                m = re.search(r"\((\d+)/(\d+)\)", ping)
                got, total = (m.groups() if m else ("0", "5"))
                ping_text = f"主机路由ping {got}/{total}"
                if got != total:
                    problems.append(ping_text)

    WORK_DIR.mkdir(exist_ok=True)
    (WORK_DIR / f"{name}-verify.txt").write_text("\n".join(raw), encoding="utf-8")

    if not neighbor_ok:
        problems.append("邻居未建立")
    if not route_ok:
        problems.append("对端路由缺失")
    text = "  ".join(["配置一致",
                      "邻居正常" if neighbor_ok else "邻居异常",
                      "对端路由正常" if route_ok else "对端路由异常",
                      ping_text])
    return not problems, text
