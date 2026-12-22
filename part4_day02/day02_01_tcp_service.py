"""在管理网桥 10.1.1.254:18899 启动可控 TCP 测试服务。"""
import socket
from datetime import datetime

HOST = "10.1.1.254"
PORT = 18899


def serve():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORT))
        server.listen(16)
        print(f"[{datetime.now():%H:%M:%S}] TCP 测试服务已监听 {HOST}:{PORT}")
        try:
            while True:
                conn, addr = server.accept()
                print(f"[{datetime.now():%H:%M:%S}] 收到来自 {addr[0]}:{addr[1]} 的连接")
                conn.close()
        except KeyboardInterrupt:
            print(f"\n[{datetime.now():%H:%M:%S}] 已停止监听 {HOST}:{PORT}")


if __name__ == "__main__":
    serve()
