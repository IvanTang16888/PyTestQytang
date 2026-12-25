"""在客户端容器（lesson16-trex）内发送小批量混合端口探测：白名单 80/8080 + 非白名单 23。"""
import socket
import time
from datetime import datetime, timezone

TARGET_IP = "10.2.1.1"
PORTS = [80, 8080, 23]
ROUNDS = 5


def send_probes():
    print(f"[{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}] 开始向 {TARGET_IP} 发送 {ROUNDS} 轮探测，端口 {PORTS}")
    for idx in range(1, ROUNDS + 1):
        for port in PORTS:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.8)
            try:
                sock.connect((TARGET_IP, port))
                status = "CONNECTED"
            except OSError as exc:
                status = type(exc).__name__
            finally:
                sock.close()
            print(f"  round={idx} dst={TARGET_IP}:{port:<4} result={status}")
        time.sleep(0.5)
    print(f"[{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}] 探测发送完成")


if __name__ == "__main__":
    send_probes()
