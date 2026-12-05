"""Airflow DAG for loading weather observations and forecasts."""

from citiflow_workflows import command_dag

dag = command_dag(
    "weather_dag",
    'if [ -n "$WEATHER_START$WEATHER_END" ]; then '
    'python -m src.batch.weather --start "$WEATHER_START" --end "$WEATHER_END"; '
    'else python -m src.batch.weather; fi',
    "15 */6 * * *",
    env={
        "WEATHER_START": "{{ dag_run.conf.get('start', '') }}",
        "WEATHER_END": "{{ dag_run.conf.get('end', '') }}",
    },
)
