# ============================================================
# 第二部分 Day05 任務 2：Airflow DAG，每 10 秒自動採集一次
#
# ⚠ 這份註解版故意「不」放在 dags/ 裡：
#   Airflow 會掃 dags/ 下所有 .py，放進去會出現兩個 dag_id 都叫 homework_tcp → 衝突
#   真正生效的是 dags/day05_02_tcp_dag.py
# ============================================================

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

# 能直接 import 是因為 compose.yml 設了 PYTHONPATH=/opt/course（作業資料夾掛在那裡）
from day05_01_collect_store import run

# Airflow 執行 task 時會把 context（這次執行的資訊）用關鍵字參數傳進來
# context['run_id'] 例：scheduled__2026-12-03T14:18:30+00:00 / manual__...
# 注意：run_id 裡的時間是「排程區間的開始」，實際執行會晚 10 秒左右
def collect(**context):
    run(run_id=context['run_id'])


with DAG(
    dag_id='homework_tcp',                   # 網頁上看到的名字
    start_date=datetime(2026, 1, 1),         # 過去的日期就好
    schedule=timedelta(seconds=10),          # 每 10 秒一次（cron 最小只到分鐘，所以用 timedelta）
    catchup=False,                           # 不要把 start_date 到現在漏掉的全部補跑
    max_active_runs=1,                       # 同時只跑一個：上一次沒跑完，下一次先等
) as dag:
    PythonOperator(
        task_id='collect_store',
        python_callable=collect,             # 給函式本身，不要加 ()
    )
