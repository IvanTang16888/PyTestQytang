"""任务2:用 RESTCONF 先 GET 整个 logging,再只 PUT trap 级别为 notifications。"""
import os
import sys

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

URL = "https://10.1.1.1/restconf/data/Cisco-IOS-XE-native:native/logging"
HEADERS = {"Accept": "application/yang-data+json",
           "Content-Type": "application/yang-data+json"}
AUTH = (os.environ["NET_DEVICE_USER"], os.environ["NET_DEVICE_PASSWORD"])
SERVER = "192.0.2.50"
NEW_SEVERITY = "notifications"


def get_logging():
    """GET 整个 logging 容器，返回（服务器列表, trap 级别）。"""
    response = requests.get(URL, headers=HEADERS, auth=AUTH, verify=False, timeout=30)
    response.raise_for_status()
    data = response.json()["Cisco-IOS-XE-native:logging"]
    servers = [item["ipv4-host"] for item in data.get("host", {}).get("ipv4-host-list", [])]
    severity = data.get("trap", {}).get("severity")
    return servers, severity


def put_severity():
    """PUT 到 …/logging/trap/severity，只替换这片叶子。"""
    body = {"Cisco-IOS-XE-native:severity": NEW_SEVERITY}
    response = requests.put(f"{URL}/trap/severity", headers=HEADERS, auth=AUTH,
                            json=body, verify=False, timeout=30)
    if response.status_code != 204:
        raise RuntimeError(f"PUT 失败：HTTP {response.status_code} {response.text}")
    return response.status_code


def main():
    servers, severity = get_logging()
    print(f"GET 读回服务器列表：{servers}")
    print(f"GET 读回 trap 级别：{severity}")
    if SERVER not in servers:
        sys.exit(f"核对失败：服务器列表中没有 {SERVER}，请先运行任务1")
    status = put_severity()
    print(f"PUT trap/severity = {NEW_SEVERITY}：HTTP {status}")
    servers, severity = get_logging()
    print(f"PUT 后服务器列表：{servers}")
    print(f"PUT 后 trap 级别：{severity}")


if __name__ == "__main__":
    main()
