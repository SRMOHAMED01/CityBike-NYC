# Architecture

```mermaid
flowchart LR
  GBFS --> Collector[Continuous Python collector] --> Bronze[Raw JSON volume]
  Bronze --> Silver[PostgreSQL observations and facts]
  GCS --> Batch[Batch ingestion]
  Weather[Open-Meteo] --> Batch
  Batch --> Silver
  Silver --> Gold[PostgreSQL serving views]
  Gold --> Dashboard[Streamlit operations board]
```

Implemented first: GBFS collection and replay, live serving views, Streamlit, the existing trip loader and on-demand Open-Meteo ingestion. The target adds Airflow scheduling, Spark with partitioned Parquet, dbt publication and weather-to-trip joins. Terraform and Prometheus/Grafana are separate deployment and observability milestones.

## Minimum jury demo

PostgreSQL, the independent GBFS collector, finite historical and weather jobs,
and Streamlit form the first runnable path. Historical and weather jobs must
produce joinable station and time keys before their results can be presented as
integrated answers. The existing trip loader and live views are bootstrap
components. The measured batch path and validated analytical publication are
separate milestones.

## Implemented data paths

The historical ZIP loader stores a generation-stamped source copy and can load
the bootstrap detail tables. The Spark job reads one or more retained archives,
validates and globally deduplicates within the supplied run, and writes
partitioned Parquet and compact summaries. A PostgreSQL transaction reconciles
those summaries before making them the active historical input.

The live collector archives each response first. A separate database worker
replays pending archives and writes status and processing metadata
transactionally. The live and analytical views remain queryable independently
of Airflow. dbt verifies candidate views and publishes versioned serving
aliases. The built-in dashboard uses the bootstrap views for credential-free
startup. This preserves a working demonstration while making the scheduled
and benchmark paths independently verifiable.
