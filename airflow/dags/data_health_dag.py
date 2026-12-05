"""Airflow DAG for reporting data health."""

from citiflow_workflows import command_dag

dag = command_dag("data_health_dag", "python -m src.serving.report platform_health", "*/15 * * * *")
