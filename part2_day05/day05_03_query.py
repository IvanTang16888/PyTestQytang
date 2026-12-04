from tcp_store import get_conn


def print_devices(cur):
    cur.execute(
        'SELECT name, status, collected_at, attempted_at, run_id '
        'FROM aiops_device ORDER BY id')
    for name, status, collected_at, attempted_at, run_id in cur.fetchall():
        print(f'{"=" * 20} {name} {"=" * 20}')
        print(f'status={status}  collected_at={collected_at}  attempted_at={attempted_at}')
        print(f'run_id={run_id}')
        print()


def print_established(cur):
    cur.execute(
        'SELECT d.name, e.local_address, e.local_port, e.foreign_address, e.foreign_port '
        'FROM aiops_tcp_established e '
        'JOIN aiops_device d ON d.id = e.device_id '
        'ORDER BY d.id, e.local_port')
    rows = cur.fetchall()
    print(f'已建立的 TCP 连接 ({len(rows)}条)')
    print(f'{"Device":<9}{"Local Address":<40}{"Port":<6}{"Foreign Address":<40}Port')
    for name, laddr, lport, faddr, fport in rows:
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
    conn.set_session(readonly=True)
    try:
        with conn.cursor() as cur:
            print_devices(cur)
            print_established(cur)
            print_listeners(cur)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
