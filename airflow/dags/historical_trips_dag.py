"""Airflow DAG for ingesting trips and publishing historical aggregates."""

from citiflow_workflows import command_dag

dag = command_dag(
    "historical_trips_dag",
    'if [ -n "$SPARK_RUN_DATASET" ]; then '
    'python -m src.batch.aggregates "$SPARK_RUN_DATASET"; else '
    'python -m src.batch.trips load "$TRIP_BUCKET" "$TRIP_OBJECT"; fi',
    env={
        "TRIP_BUCKET": "{{ dag_run.conf.get('bucket', 'dbtaquila-bikeshare-history') }}",
        "TRIP_OBJECT": "{{ dag_run.conf.get('object', '') }}",
        "SPARK_RUN_DATASET": "{{ dag_run.conf.get('spark_dataset', '') }}",
    },
)
