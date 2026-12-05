"""Airflow DAG for replaying archived GBFS observations."""

from citiflow_workflows import command_dag

dag = command_dag("gbfs_replay_dag", "python -m src.speed.collector --replay")
