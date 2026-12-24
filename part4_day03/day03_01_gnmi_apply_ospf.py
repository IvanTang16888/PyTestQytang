"""PART4 第3天任务1：用 gNMI 下发两台 C9800（接口 update / OSPF 1 replace），再 Get 读回核对。"""
import os
import sys
from pathlib import Path

import yaml
from pygnmi.client import gNMIclient

YAML_FILE = Path(__file__).resolve().parent / "device_ospf.yaml"
NATIVE = "rfc7951:/Cisco-IOS-XE-native:native"
OSPF_PROC = NATIVE + "/router/Cisco-IOS-XE-ospf:router-ospf/ospf/process-id[id={pid}]"


def load_inventory():
    data = yaml.safe_load(YAML_FILE.read_text(encoding="utf-8"))
    common = data["common"]
    common["password"] = os.environ.get("NET_DEVICE_PASSWORD", common["password"])
    return common, data["devices"]


def l3_ip(item):
    return {
        "address": {"primary": {"address": item["ip"], "mask": item["mask"]}},
        "Cisco-IOS-XE-ospf:router-ospf": {"ospf": {"network": {"point-to-point": [None]}}},
    }


def interface_updates(dev):
    updates = []
    for gi in dev["interfaces"]["gigabit_ethernet"]:
        path = NATIVE + f"/interface/GigabitEthernet[name={gi['name']}]"
        body = {"name": str(gi["name"]), "description": gi["description"],
                "switchport-conf": {"switchport": False}, "ip": l3_ip(gi)}
        updates.append((path, body))
    for lo in dev["interfaces"]["loopback"]:
        path = NATIVE + f"/interface/Loopback[name={lo['name']}]"
        body = {"name": int(lo["name"]), "description": lo["description"], "ip": l3_ip(lo)}
        updates.append((path, body))
    return updates


def ospf_replace(dev):
    ospf = dev["ospf"]
    path = OSPF_PROC.format(pid=ospf["process_id"])
    networks = [{"ip": n["ip"], "wildcard": n["wildcard"], "area": n["area"]}
                for n in ospf["networks"]]
    body = {"id": ospf["process_id"], "router-id": ospf["router_id"], "network": networks}
    return path, body


def ip_key(net):
    return tuple(int(x) for x in net["ip"].split("."))


def apply_device(common, dev):
    pid = dev["ospf"]["process_id"]
    ospf_path, ospf_body = ospf_replace(dev)
    with gNMIclient(target=(dev["host"], common["port"]), username=common["username"],
                    password=common["password"], path_root=common["ca_cert"]) as gc:
        resp = gc.set(replace=[(ospf_path, ospf_body)], update=interface_updates(dev),
                      encoding="json_ietf")
        ops = [r["op"] for r in resp["response"]]
        print(f"[{dev['name']} {dev['host']}] gNMI 下发完成：ops={ops}")
        got = gc.get(path=[ospf_path], encoding="json_ietf")
    proc = got["notification"][0]["update"][0]["val"]
    nets = sorted(proc.get("network", []), key=ip_key)
    print(f"[{dev['name']}] Get 读回 OSPF 进程 {pid}：router-id={proc['router-id']} 宣告网段数={len(nets)}")
    print(f"{'Network':<20}{'Wildcard':<20}Area")
    for n in nets:
        print(f"{n['ip']:<20}{n['wildcard']:<20}{n['area']}")
    print()


def main():
    common, devices = load_inventory()
    failed = []
    for dev in devices:
        try:
            apply_device(common, dev)
        except Exception as e:
            print(f"[{dev['name']} {dev['host']}] 下发失败：{e}")
            failed.append(dev["name"])
    if failed:
        sys.exit(f"失败设备：{failed}")


if __name__ == "__main__":
    main()
