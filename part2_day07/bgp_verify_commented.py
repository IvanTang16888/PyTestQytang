# ============================================================
# 第二部分 Day07 任務 2：BGP 業務核驗（學習版，結果與 bgp_verify.py 相同）
#
# 只讀，每台設備 3 項：
#   鄰居     show ip bgp neighbors 172.16.2.2 | include BGP state   → BGP state = Established
#   對端路由 show ip route 10.102.2.2 255.255.255.255              → Known via "bgp 65001"、下一跳 172.16.2.2
#   ping     ping 10.102.2.2 repeat 5 source Loopback100          → Success rate is 100 percent (5/5)
# 全部資料（對端、前綴、來源介面、帳密）都從 Excel 來，不寫死 IP
# 每個指令的原文寫到 work/C8Kv1-verify.txt
# ============================================================

import re
from ipaddress import ip_interface
from pathlib import Path

from netmiko import ConnectHandler

WORK_DIR = Path(__file__).resolve().parent / "work"


# 用鄰居 IP 找對端設備：哪台設備的介面 IP 等於 peer_ip
# find_peer(plans, '172.16.2.2') → 'C8Kv2'
def find_peer(plans, peer_ip):
    for name, plan in plans.items():
        if any(row["address"] == peer_ip for row in plan["interfaces"]):
            return name
    raise ValueError(f"Excel 中找不到接口地址为 {peer_ip} 的设备")


# 核驗一台設備；回傳 (是否全部正常, 結論文字)
def verify_device(name, plans):
    plan = plans[name]
    mgmt = next(row for row in plan["interfaces"] if row["is_management"] == "true")  # 連線位址 10.1.1.1
    own = plan["networks"][0]["prefix"]                    # 自己宣告的前綴 10.101.1.1（任務3 後是 .11）
    # ping 的來源介面 = IP 等於自己宣告前綴的那個介面 → Loopback100
    source = next(row["name"] for row in plan["interfaces"] if row["address"] == own)

    problems = []          # 不正常的項目
    raw = []               # 每個指令的原文 → work/
    with ConnectHandler(device_type="cisco_ios", host=mgmt["address"],
                        username=plan["device"]["username"],
                        password=plan["device"]["password"]) as conn:
        # 內部函式：送指令 + 記錄原文，一次做完
        def run(cmd):
            out = conn.send_command(cmd, read_timeout=30)
            raw.append(f"{name}# {cmd}\n{out}\n")
            return out

        neighbor_ok = route_ok = True
        ping_text = ""
        for nb in plan["neighbors"]:                       # C8Kv1 只有 1 個鄰居 172.16.2.2
            if "Established" not in run(f"show ip bgp neighbors {nb['peer_ip']} | include BGP state"):
                neighbor_ok = False
            # 對端宣告的前綴 = 我應該學到的路由（C8Kv1 → C8Kv2 的 10.102.2.2/32）
            for net in plans[find_peer(plans, nb["peer_ip"])]["networks"]:
                mask = ip_interface(f"0.0.0.0/{net['prefix_length']}").netmask   # 32 → 255.255.255.255
                route = run(f"show ip route {net['prefix']} {mask}")
                # 要從 BGP 學到，而且下一跳是鄰居
                if 'Known via "bgp' not in route or nb["peer_ip"] not in route:
                    route_ok = False
                # 註：ping 不支援「| include」過濾，所以取整段輸出再用正則找 (5/5)
                ping = run(f"ping {net['prefix']} repeat 5 source {source}")
                m = re.search(r"\((\d+)/(\d+)\)", ping)     # 'Success rate is 100 percent (5/5)' → ('5', '5')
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
    # 「配置一致」是固定字：配置不一致時，前面的 Ansible 核驗就已經 RuntimeError，不會走到這裡
    text = "  ".join(["配置一致",
                      "邻居正常" if neighbor_ok else "邻居异常",
                      "对端路由正常" if route_ok else "对端路由异常",
                      ping_text])
    return not problems, text                              # problems 是空的 → True
