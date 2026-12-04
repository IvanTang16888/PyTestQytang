import psycopg2

DB_CONFIG = {
    'host': 'postgres',
    'port': 5432,
    'dbname': 'tcp_homework',
    'user': 'course',
    'password': 'Cisc0123',
}

DEVICES = [
    {'name': 'C8Kv1', 'host': '10.1.1.1'},
    {'name': 'C8Kv2', 'host': '10.1.1.2'},
]


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def filter_rows(rows):
    established = []
    listeners = []
    seen = set()
    for row in rows:
        if row['state'] == 'ESTAB':
            established.append(row)
        elif row['state'] == 'LISTEN' and '.' in row['local_addr']:
            key = (row['local_addr'], row['local_port'])
            if key not in seen:
                seen.add(key)
                listeners.append(row)
    return established, listeners


def save_success(name, established, listeners, run_id):
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute('SELECT id FROM aiops_device WHERE name = %s', (name,))
                device_id = cur.fetchone()[0]
                cur.execute('DELETE FROM aiops_tcp_established WHERE device_id = %s', (device_id,))
                cur.execute('DELETE FROM aiops_tcp_listener WHERE device_id = %s', (device_id,))
                for r in established:
                    cur.execute(
                        'INSERT INTO aiops_tcp_established '
                        '(device_id, local_address, local_port, foreign_address, foreign_port) '
                        'VALUES (%s, %s, %s, %s, %s)',
                        (device_id, r['local_addr'], int(r['local_port']),
                         r['foreign_addr'], int(r['foreign_port'])))
                for r in listeners:
                    cur.execute(
                        'INSERT INTO aiops_tcp_listener (device_id, local_address, local_port) '
                        'VALUES (%s, %s, %s)',
                        (device_id, r['local_addr'], int(r['local_port'])))
                cur.execute(
                    "UPDATE aiops_device SET status = 'ok', error_type = '', "
                    'collected_at = now(), attempted_at = now(), run_id = %s '
                    'WHERE id = %s',
                    (run_id, device_id))
    finally:
        conn.close()


def save_failure(name, error_type, run_id):
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE aiops_device SET status = 'failed', error_type = %s, "
                    'attempted_at = now(), run_id = %s '
                    'WHERE name = %s',
                    (error_type, run_id, name))
    finally:
        conn.close()
