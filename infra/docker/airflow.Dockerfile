FROM apache/airflow:2.10.5-python3.12
USER airflow
RUN python -m venv /home/airflow/citiflow-task \
    && /home/airflow/citiflow-task/bin/pip install --no-cache-dir \
    "dbt-core==1.12.8" "dbt-postgres>=1.9,<2" \
    "google-cloud-storage==3.17.3" "psycopg[binary]==3.2.12" "pydantic>=2.10,<3" \
    && /home/airflow/citiflow-task/bin/pip check
WORKDIR /opt/citiflow
COPY --chown=airflow:root src src
COPY --chown=airflow:root dbt dbt
COPY --chown=airflow:root airflow/dags /opt/airflow/dags
RUN mkdir -p /opt/airflow/citiflow-data
