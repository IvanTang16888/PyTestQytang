from concurrent.futures import ThreadPoolExecutor
from day04_01_tcp import get_tcp_rows
from tcp_store import DEVICES, filter_rows, save_success, save_failure, get_conn

USERNAME = 'admin'
PASSWORD = 'Cisc0123'


def collect_one(device, run_id):
    name = device['name']
    try:
        output, rows, source = get_tcp_rows(device, USERNAME, PASSWORD)
        if source == '原文':
            raise ValueError('解析失败, 只得到原文')
        established, listeners = filter_rows(rows)
        save_success(name, established, listeners, run_id)
        return name, 'ok', len(established), len(listeners)
    except Exception as e:
        save_failure(name, type(e).__name__, run_id)
        return name, 'failed', 0, 0


def run(run_id='manual'):
    with ThreadPoolExecutor(max_workers=len(DEVICES)) as pool:
        results = list(pool.map(lambda d: collect_one(d, run_id), DEVICES))
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            for name, status, est, lis in results:
                cur.execute('SELECT collected_at FROM aiops_device WHERE name = %s', (name,))
                collected_at = cur.fetchone()[0]
                ts = collected_at.isoformat(timespec='seconds') if collected_at else '-'
                print(f'{name:<9}status={status}  established={est:<4}listeners={lis:<4}collected_at={ts}')
    finally:
        conn.close()
    failed = [r[0] for r in results if r[1] == 'failed']
    if failed:
        raise RuntimeError(f'采集失败: {", ".join(failed)}')


if __name__ == '__main__':
    run()
