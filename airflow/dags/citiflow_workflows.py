"""Shared settings for finite CitiFlow workflows."""

import os
from datetime import timedelta

import pendulum
from airflow import DAG
from airflow.operators.bash import BashOperator


def command_dag(dag_id: str, command: str, schedule: str | None = None,
                env: dict[str, str] | None = None) -> DAG:
    dag = DAG(
        dag_id=dag_id,
        start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
        schedule=schedule,
        catchup=False,
        max_active_runs=1,
        default_args={
            "retries": 2,
            "retry_delay": timedelta(minutes=1),
            "retry_exponential_backoff": True,
            "execution_timeout": timedelta(hours=2),
        },
    )
    BashOperator(
        task_id="run",
        bash_command='export PATH="/home/airflow/citiflow-task/bin:$PATH"\n' + command,
        cwd=os.environ.get("CITIFLOW_PROJECT_DIR", "/opt/citiflow"),
        env=env,
        append_env=True,
        dag=dag,
    )
    return dag
