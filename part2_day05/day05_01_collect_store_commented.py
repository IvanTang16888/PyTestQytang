# ============================================================
# 第二部分 Day05 任務 1：採集兩台 TCP 狀態，存進 PostgreSQL
#
# 流程：
#   1. 兩台同時 SSH，用 day04 的 get_tcp_rows 解析
#   2. 解析成功 → save_success（一個交易換掉明細）
#      任何錯誤 → save_failure（status=failed，保留舊明細）
#   3. 印每台一行摘要
#   4. 有任何一台失敗 → raise，讓 Airflow 的 task 顯示失敗
#
# 執行：docker compose exec airflow python /opt/course/day05_01_collect_store.py
# Airflow DAG 也是呼叫這裡的 run(run_id=...)
# ============================================================

from concurrent.futures import ThreadPoolExecutor
from day04_01_tcp import get_tcp_rows               # import 重用，不複製程式碼
from tcp_store import DEVICES, filter_rows, save_success, save_failure, get_conn

USERNAME = 'admin'
PASSWORD = 'Cisc0123'


def collect_one(device, run_id):
    name = device['name']
    try:
        output, rows, source = get_tcp_rows(device, USERNAME, PASSWORD)
        if source == '原文':                         # 題目規定：只拿到原文要當失敗
            raise ValueError('解析失败, 只得到原文')
        established, listeners = filter_rows(rows)
        save_success(name, established, listeners, run_id)
        return name, 'ok', len(established), len(listeners)
    except Exception as e:
        # type(e).__name__ → 錯誤類別名稱，例：NetmikoTimeoutException、ValueError
        save_failure(name, type(e).__name__, run_id)
        return name, 'failed', 0, 0


# run_id 預設 'manual'：手動跑時用；Airflow 會傳 scheduled__2026-12-03T14:18:30+00:00 這種
def run(run_id='manual'):
    # pool.map 只能傳一個參數 → 用 lambda 把 run_id 一起帶進去
    # list(...) 等全部做完才往下走
    with ThreadPoolExecutor(max_workers=len(DEVICES)) as pool:
        results = list(pool.map(lambda d: collect_one(d, run_id), DEVICES))
    # 再開一條連線，查回 collected_at 印出來（確認真的有寫進去）
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            for name, status, est, lis in results:
                cur.execute('SELECT collected_at FROM aiops_device WHERE name = %s', (name,))
                collected_at = cur.fetchone()[0]
                # isoformat(timespec='seconds') → 2026-12-03T14:05:12+00:00（去掉微秒）
                # 從來沒成功過 → collected_at 是 None → 印 '-'
                ts = collected_at.isoformat(timespec='seconds') if collected_at else '-'
                print(f'{name:<9}status={status}  established={est:<4}listeners={lis:<4}collected_at={ts}')
    finally:
        conn.close()
    # 列表推導式：挑出失敗的設備名稱
    failed = [r[0] for r in results if r[1] == 'failed']
    if failed:
        raise RuntimeError(f'采集失败: {", ".join(failed)}')   # Airflow 看到例外 → task failed


if __name__ == '__main__':
    run()
