"""PART4 第1天任务1：每 60 秒用 SNMPv3 采集 C8Kv1 进程表并写入 PostgreSQL。"""
from datetime import timedelta

import pendulum
from airflow.sdk import DAG, task

with DAG(
    "hw04_day01_process_snmp",
    start_date=pendulum.datetime(2026, 12, 1, tz="Asia/Shanghai"),
    schedule=timedelta(seconds=60),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    default_args={"retries": 0},
    tags=["hw04", "snmp"],
) as dag:

    @task
    def collect_process_batch() -> str:
        from day01_collect import run_once
        return run_once()

    collect_process_batch()
