"""任务1:用 NETCONF 在 C8Kv1 写入日志服务器 192.0.2.50 和 trap 级别 warnings,再读回核对。"""
import os
import sys

from ncclient import manager

HOST = "10.1.1.1"
SERVER = "192.0.2.50"
SEVERITY = "warnings"
NS = {"ios": "http://cisco.com/ns/yang/Cisco-IOS-XE-native"}


def connect():
    """用 NETCONF over SSH(830 端口）连接 C8Kv1。"""
    return manager.connect(host=HOST, port=830,
                           username=os.environ["NET_DEVICE_USER"],
                           password=os.environ["NET_DEVICE_PASSWORD"],
                           hostkey_verify=False, allow_agent=False, look_for_keys=False,
                           timeout=45)


def write_syslog(session):
    """edit-config 写入日志服务器和 trap 级别（合并写入，不删除其他配置）。"""
    config = f"""
<config xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">
  <native xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-native">
    <logging>
      <host>
        <ipv4-host-list>
          <ipv4-host>{SERVER}</ipv4-host>
        </ipv4-host-list>
      </host>
      <trap>
        <severity>{SEVERITY}</severity>
      </trap>
    </logging>
  </native>
</config>"""
    return session.edit_config(target="running", config=config)


def read_logging(session):
    """get-config 读回 logging 子树，返回（服务器列表, trap 级别）。"""
    subtree = """
<native xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-native">
  <logging/>
</native>"""
    reply = session.get_config(source="running", filter=("subtree", subtree))
    data = reply.data_ele
    servers = [n.text for n in data.findall(".//ios:logging/ios:host/ios:ipv4-host-list/ios:ipv4-host", NS)]
    severity = data.findtext(".//ios:logging/ios:trap/ios:severity", namespaces=NS)
    return servers, severity


def main():
    with connect() as session:
        write_syslog(session)
        print(f"edit-config 写入：logging host {SERVER}，logging trap {SEVERITY}")
        servers, severity = read_logging(session)
    print(f"读回服务器列表：{servers}")
    print(f"读回 trap 级别：{severity}")
    if SERVER not in servers or severity != SEVERITY:
        sys.exit("核对失败：服务器或级别与预期不一致")
    print("核对通过")


if __name__ == "__main__":
    main()
