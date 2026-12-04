from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from day05_01_collect_store import run


def collect(**context):
    run(run_id=context['run_id'])


with DAG(
    dag_id='homework_tcp',
    start_date=datetime(2026, 1, 1),
    schedule=timedelta(seconds=10),
    catchup=False,
    max_active_runs=1,
) as dag:
    PythonOperator(
        task_id='collect_store',
        python_callable=collect,
    )
