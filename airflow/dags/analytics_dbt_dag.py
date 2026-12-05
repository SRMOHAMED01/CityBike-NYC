from citiflow_workflows import command_dag

dag = command_dag("analytics_dbt_dag", "python -m src.serving.dbt_runner")
