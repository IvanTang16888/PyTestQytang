"""任务3:只用 NETCONF get-config 读回 logging,确认服务器仍在、级别已是 notifications。"""
import sys

from day05_01_syslog import SERVER, connect, read_logging

EXPECTED = {"notifications", "5"}


def main():
    with connect() as session:
        servers, severity = read_logging(session)
    print(f"NETCONF 读回服务器列表：{servers}")
    print(f"NETCONF 读回 trap 级别：{severity}")
    if SERVER not in servers:
        sys.exit(f"核对失败：服务器列表中没有 {SERVER}")
    if severity not in EXPECTED:
        sys.exit(f"核对失败:trap 级别是 {severity}，不是 notifications(5)")
    print(f"日志服务器仍包含 {SERVER},trap 级别已从 warnings(4)改为 notifications(5)")


if __name__ == "__main__":
    main()
