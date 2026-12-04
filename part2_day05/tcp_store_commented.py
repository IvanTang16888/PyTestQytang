# ============================================================
# 第二部分 Day05：資料庫存取（psycopg2，直接寫 SQL，不用 ORM）
#
# 提供給 day05_01_collect_store.py 使用：
#   DB_CONFIG / DEVICES   連線參數、設備清單
#   get_conn()            開一條 PostgreSQL 連線
#   filter_rows(rows)     ESTAB 全收；LISTEN 只收 IPv4，地址+port 去重
#   save_success(...)     一個交易：刪舊明細 → 寫新明細 → 設備 status=ok
#   save_failure(...)     只改設備 status=failed，舊明細保留
# ============================================================

import psycopg2

# 在容器裡跑 → host 是 compose 的服務名稱 postgres，port 是容器內的 5432
# 帳密要跟 compose.yml 的 POSTGRES_USER / POSTGRES_PASSWORD 一樣
# dbname = init.sql 建的 tcp_homework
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
    return psycopg2.connect(**DB_CONFIG)            # ** 把 dict 拆成 host=..., port=... 參數


def filter_rows(rows):
    established = []
    listeners = []
    seen = set()                                    # 記錄看過的 (地址, port)
    for row in rows:
        if row['state'] == 'ESTAB':                 # ESTAB：IPv4、IPv6 都收
            established.append(row)
        elif row['state'] == 'LISTEN' and '.' in row['local_addr']:
            # 同一個地址+port 可能出現兩次 → 表上有 UNIQUE，重複寫會報錯，所以先去重
            key = (row['local_addr'], row['local_port'])
            if key not in seen:
                seen.add(key)
                listeners.append(row)
    return established, listeners


def save_success(name, established, listeners, run_id):
    conn = get_conn()
    try:
        # with conn: = 一個交易
        #   區塊正常結束 → 自動 COMMIT
        #   中間出錯     → 自動 ROLLBACK（刪掉的舊資料會回來）
        # 注意：with conn 不會關連線，所以外面還要 finally: conn.close()
        with conn:
            with conn.cursor() as cur:
                # 用名稱查 device_id（init.sql 已經先放好 C8Kv1、C8Kv2）
                # %s 是參數佔位，值放後面的 tuple → psycopg2 會幫忙加引號、防 SQL injection
                # (name,) 一個元素的 tuple 要有逗號
                cur.execute('SELECT id FROM aiops_device WHERE name = %s', (name,))
                device_id = cur.fetchone()[0]       # fetchone() → (1,) → [0] 取出 1
                # 先刪這台的舊明細 → 再寫新的 → 筆數不會累加
                cur.execute('DELETE FROM aiops_tcp_established WHERE device_id = %s', (device_id,))
                cur.execute('DELETE FROM aiops_tcp_listener WHERE device_id = %s', (device_id,))
                for r in established:
                    # 兩個字串並排會自動接成一個（Python 語法），方便換行
                    cur.execute(
                        'INSERT INTO aiops_tcp_established '
                        '(device_id, local_address, local_port, foreign_address, foreign_port) '
                        'VALUES (%s, %s, %s, %s, %s)',
                        (device_id, r['local_addr'], int(r['local_port']),
                         r['foreign_addr'], int(r['foreign_port'])))   # port 欄位是 INTEGER → int()
                for r in listeners:
                    cur.execute(
                        'INSERT INTO aiops_tcp_listener (device_id, local_address, local_port) '
                        'VALUES (%s, %s, %s)',
                        (device_id, r['local_addr'], int(r['local_port'])))
                # 成功：status=ok、清掉 error_type、兩個時間都更新成 now()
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
                # 失敗：只改設備那一行，不動明細表 → 保留上一次成功的資料
                # collected_at 不更新（代表「最後一次成功」），attempted_at 更新（代表「最後一次嘗試」）
                cur.execute(
                    "UPDATE aiops_device SET status = 'failed', error_type = %s, "
                    'attempted_at = now(), run_id = %s '
                    'WHERE name = %s',
                    (error_type, run_id, name))
    finally:
        conn.close()
