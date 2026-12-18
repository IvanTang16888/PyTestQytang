"""把 NetBox 接口页与 IP 地址页的变化，交给课堂设备 PATCH 接口。"""
import os
from ipaddress import ip_interface

import requests

TARGET = ("C8Kv1", "Loopback1090")
DEVICE_API = "http://127.0.0.1:8000/devices/C8Kv1/interfaces/Loopback1090"
NETBOX_API = "http://netbox:8080/api"
IGNORED = {"result": "ignored"}


def on_event(payload, token):
    # 1. 判断事件类型：接口更新，或 IP 地址新建/更新；其余一律忽略
    event = payload["event"]
    object_type = payload.get("object_type", payload.get("model"))
    data = payload["data"]
    snapshots = payload.get("snapshots") or {}
    before = snapshots.get("prechange") or {}
    after = snapshots.get("postchange") or {}

    if object_type in {"dcim.interface", "interface"} and event == "updated":
        target = (data["device"]["name"], data["name"])
        # 2. 只取启停、描述中本次变化的字段
        changes = {key: after[key] for key in ("enabled", "description")
                   if key in after and before.get(key) != after[key]}
    elif object_type in {"ipam.ipaddress", "ipaddress"} and event in {"created", "updated"}:
        if ip_interface(data["address"]).version != 4:
            return IGNORED
        if data.get("assigned_object_type") != "dcim.interface" or not data.get("assigned_object_id"):
            return IGNORED
        if event == "updated" and all(before.get(key) == after.get(key)
                                      for key in ("address", "assigned_object_id")):
            return IGNORED
        target = interface_owner(data["assigned_object_id"])
        changes = {"ip": data["address"]}
    else:
        return IGNORED

    # 3. 只处理 C8Kv1 / Loopback1090，有变化才调用一次设备 PATCH
    if target != TARGET or not changes:
        return IGNORED
    response = requests.patch(DEVICE_API, json=changes, timeout=60,
                              headers={"Authorization": f"Bearer {token}"})
    if response.status_code != 204:
        raise RuntimeError(f"设备 PATCH 失败：HTTP {response.status_code}")
    return {"result": "updated", "patch": changes}


def interface_owner(interface_id):
    """用 NetBox REST API 查出接口所属设备名和接口名。"""
    response = requests.get(f"{NETBOX_API}/dcim/interfaces/{interface_id}/", timeout=(3, 5),
                            headers={"Authorization": f"Bearer {os.environ['NETBOX_TOKEN']}"})
    response.raise_for_status()
    record = response.json()
    return record["device"]["name"], record["name"]
