from citiflow_workflows import command_dag

dag = command_dag("rebalancing_dag", "python -m src.serving.report rebalancing")
