# Architecture

```mermaid
flowchart LR
  GCS["Batch 1 · GCS monthly trip ZIPs"] --> TripRaw["Bronze · versioned ZIP"]
  TripRaw --> Spark["Spark · validate, deduplicate, aggregate"]
  Spark --> Trips["Silver · Parquet and PostgreSQL trip summaries"]
  Weather["Batch 2 · Open-Meteo"] --> WeatherRaw["Bronze · raw hourly JSON"]
  WeatherRaw --> WeatherSilver["Silver · observed and forecast hours, UTC"]
  GBFS["Stream · Citi Bike GBFS"] --> Collector["Independent TTL-aware collector"]
  Collector --> LiveRaw["Bronze · raw station JSON"]
  LiveRaw --> LiveSilver["Silver · replayable PostgreSQL station snapshots"]
  Trips --> Gold["Gold · PostgreSQL serving views"]
  WeatherSilver --> Gold
  LiveSilver --> Gold
  Gold --> Dashboard["Streamlit · operations, analysis and pipeline health"]
```

Airflow can schedule finite jobs and replay. The collector runs continuously on
its own. dbt builds and checks candidate views before publication. Streamlit
reads Gold views from PostgreSQL through its read-only role.

## Why the organizer provides history

`gs://dbtaquila-bikeshare-history` supplies completed trips. These records
provide the baseline for expected station departures, busiest routes, ridership
trends and electric-bike share. Open-Meteo adds hourly weather so trips can be
compared across rainy and dry hours. Citi Bike GBFS supplies the current bike
and dock inventory used to measure observed station outages. The lost-trip
estimate combines this live evidence with the historical departure baseline.

| Process | Health and data-quality KPIs | Business output |
| --- | --- | --- |
| Historical trips | Read, published, rejected, duplicate and out-of-period rows, rejection rate, Spark run time when reported, and NYC station ID match rate | Hourly demand, directional routes, monthly trips and electric share |
| Weather | Loaded hours by source, time coverage, last import, missing rain values | Rainy/dry comparison joined to historical trips |
| Live GBFS | Processed snapshots by feed, latest snapshot age, accepted and rejected rows, rejection rate, fresh stations, and publication P95 | Current availability, observed outage duration and inputs to unmet demand |

The Platform Health page distinguishes the detailed ZIP loader manifest from
the active Spark publication. Rejection rates divide rejected records by input
records. Duplicates and rows outside the selected period are tracked separately.
Older Spark publications can lack manifest counters. GBFS P95 measures
acquisition-to-Silver publication over 24 hours. Snapshot totals count committed
archives and do not measure all HTTP attempts.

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
