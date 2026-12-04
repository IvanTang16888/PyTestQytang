# ============================================================
# 第二部分 Day05 任務 3：從資料庫查回採集結果（唯讀）
#
# 印 3 段：
#   1. 每台設備的 status / collected_at / attempted_at / run_id
#   2. 已建立的 TCP 连接（JOIN 設備表拿名稱）
#   3. IPv4 侦听端口（JOIN 設備表拿名稱）
#
# 執行：docker compose exec airflow python /opt/course/day05_03_query.py
# ============================================================

from tcp_store import get_conn


def print_devices(cur):
    cur.execute(
        'SELECT name, status, collected_at, attempted_at, run_id '
        'FROM aiops_device ORDER BY id')
    # fetchall() → list of tuple；for 後面直接拆成 5 個變數（順序 = SELECT 的順序）
    for name, status, collected_at, attempted_at, run_id in cur.fetchall():
        print(f'{"=" * 20} {name} {"=" * 20}')
        print(f'status={status}  collected_at={collected_at}  attempted_at={attempted_at}')
        print(f'run_id={run_id}')
        print()


def print_established(cur):
    # e、d 是表的別名（alias）：aiops_tcp_established e → 後面用 e.xxx 就好
    # JOIN ... ON d.id = e.device_id → 用外鍵把設備名稱接過來
    cur.execute(
        'SELECT d.name, e.local_address, e.local_port, e.foreign_address, e.foreign_port '
        'FROM aiops_tcp_established e '
        'JOIN aiops_device d ON d.id = e.device_id '
        'ORDER BY d.id, e.local_port')
    rows = cur.fetchall()
    print(f'已建立的 TCP 连接 ({len(rows)}条)')
    print(f'{"Device":<9}{"Local Address":<40}{"Port":<6}{"Foreign Address":<40}Port')
    for name, laddr, lport, faddr, fport in rows:
        # INET 欄位 psycopg2 回傳字串，INTEGER 回傳 int → 都能直接 :< 對齊
        print(f'{name:<9}{laddr:<40}{lport:<6}{faddr:<40}{fport}')
    print()


def print_listeners(cur):
    cur.execute(
        'SELECT d.name, l.local_address, l.local_port '
        'FROM aiops_tcp_listener l '
        'JOIN aiops_device d ON d.id = l.device_id '
        'ORDER BY d.id, l.local_port')
    rows = cur.fetchall()
    print(f'IPv4 侦听端口 ({len(rows)}条)')
    print(f'{"Device":<9}{"Local Address":<16}Port')
    for name, laddr, lport in rows:
        print(f'{name:<9}{laddr:<16}{lport}')


def main():
    conn = get_conn()
    conn.set_session(readonly=True)          # 唯讀連線：這支只查，不小心寫入會直接報錯
    try:
        with conn.cursor() as cur:           # 三段共用同一個 cursor
            print_devices(cur)
            print_established(cur)
            print_listeners(cur)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
