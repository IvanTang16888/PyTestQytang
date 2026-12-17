import requests
import urllib3

ASA = "https://10.1.1.10"
AUTH = ("admin", "Cisc0Net.com!")
OBJ_NAME = "H15_WEB"

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def main():
    s = requests.Session()
    s.verify = False
    s.headers.update({"User-Agent": "REST API Agent"})

    # ① 取得令牌：Basic 认证，令牌在响应头
    r = s.post(f"{ASA}/api/tokenservices", auth=AUTH, timeout=30)
    r.raise_for_status()
    s.headers["X-Auth-Token"] = r.headers["X-Auth-Token"]
    print(f"① 令牌    {r.status_code}")

    # ② 创建主机对象 H15_WEB
    obj = {
        "kind": "object#NetworkObj",
        "name": OBJ_NAME,
        "host": {"kind": "IPv4Address", "value": "192.168.15.20"},
    }
    r = s.post(f"{ASA}/api/objects/networkobjects", json=obj, timeout=30)
    r.raise_for_status()
    print(f"② 对象    {r.status_code}  {r.headers.get('Location')}")

    # ③ outside 入站规则：目的地址引用对象
    rule = {
        "permit": True,
        "active": True,
        "sourceAddress": {"kind": "IPv4Address", "value": "172.16.1.1"},
        "destinationAddress": {"kind": "objectRef#NetworkObj", "objectId": OBJ_NAME},
        "destinationService": {"kind": "TcpUdpService", "value": "tcp/443"},
    }
    r = s.post(f"{ASA}/api/access/in/outside/rules", json=rule, timeout=30)
    r.raise_for_status()
    print(f"③ 规则    {r.status_code}  {r.headers.get('Location')}")


if __name__ == "__main__":
    main()
