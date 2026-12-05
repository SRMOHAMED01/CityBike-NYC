# CitiFlow Intelligence

Citi Bike NYC operations, demand intelligence and rebalancing platform. The first delivery runs a continuous GBFS collector, PostgreSQL and a Streamlit live board.

## Run locally

```powershell
docker compose up -d --build --wait
docker compose logs -f collector
```

Open [the operations board](http://localhost:8501). Wait for the initial station, region, and availability snapshots. The collector keeps ingesting while the dashboard is closed. Docker volumes hold PostgreSQL and the raw GBFS archive. Use `docker compose down` to stop services and retain the volumes.

```powershell
docker compose exec -T db psql -U citiflow -d citiflow -c "SELECT endpoint, count(*), sum(accepted), sum(rejected) FROM bronze.gbfs_load GROUP BY endpoint;"
docker compose exec -T db psql -U citiflow -d citiflow -c "SELECT state, stale, count(*) FROM gold.live_board GROUP BY state, stale;"
docker compose exec collector python -m src.speed.collector --replay
```

## Historical trips

The bootstrap loader imports all CSV parts from a named GCS ZIP. The verified bucket is `gs://dbtaquila-bikeshare-history` and lists archives from January through October 2026. Keep the key outside the repository and mount it read-only.

```powershell
$tripKey = Join-Path $env:USERPROFILE 'Downloads/gcs-key.json'
docker compose run --rm -v "${tripKey}:/run/secrets/gcs.json:ro" -e GOOGLE_APPLICATION_CREDENTIALS=/run/secrets/gcs.json batch python -m src.batch.trips load dbtaquila-bikeshare-history 202604-citibike-tripdata.zip
```

## Design

[Jury presentation](docs/JURY_PRESENTATION.md) · [Requirements](docs/REQUIREMENTS.md) · [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) · [Decisions](docs/ADR.md) · [Data model](docs/DATA_MODEL.md) · [Contracts](docs/DATA_CONTRACTS.md) · [Business rules](docs/BUSINESS_RULES.md)

## Weather

Run the historical loader with a UTC date range or omit both dates for the forecast.

    docker compose run --rm batch python -m src.batch.weather --start 2026-01-01 --end 2026-01-02

## Existing database volumes

Compose initialization scripts run on a new database. Apply the additive SQL
to an existing volume before restarting the dashboard with its read-only role.
Run these PowerShell commands from the repository root without deleting volumes.

```powershell
docker compose up -d --wait db
foreach ($file in @('sql/schema.sql', 'src/batch/trip_schema.sql', 'src/batch/weather_schema.sql', 'sql/analytics.sql')) {
    Get-Content -Raw $file | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U citiflow -d citiflow
    if ($LASTEXITCODE) { throw "Migration failed: $file" }
}
docker compose exec -T db sh /docker-entrypoint-initdb.d/05-dashboard-role.sh
docker compose up -d --build --wait
```

## Credential-free demo

Use a separate Compose project and seed it with synthetic observations. Stop the
real dashboard first if it already binds port 8501.

```powershell
$demo = @('-p', 'citiflow-demo', '-f', 'compose.yaml', '-f', 'compose.demo.yaml')
docker compose @demo up -d --build --wait db dashboard
Get-Content -Raw sql/demo.sql | docker compose @demo exec -T db psql -v ON_ERROR_STOP=1 -U citiflow -d citiflow
```

The dashboard labels each page as synthetic. Rerun the seed to renew the rolling
GBFS observations. Start the demo without the collector to keep source modes isolated.

## Optional orchestration and monitoring

```powershell
docker compose -f compose.yaml -f compose.airflow.yaml --profile orchestration up -d --build
docker compose -f compose.yaml -f compose.monitoring.yaml --profile monitoring up -d
```

Airflow uses a separate PostgreSQL database and serves locally on port 8080.
Create a local Airflow user with `airflow users create` in the scheduler
container. Trigger historical loads with an `object` value in the DAG run
configuration. Mount a replacement credential into the scheduler read-only
and set `GOOGLE_APPLICATION_CREDENTIALS` in that container for real-data tasks.
Prometheus and Grafana bind to loopback ports 9090 and 3000.

## Local Spark benchmark

On Linux with Java 17+ and the development dependencies installed, run:

```shell
python -m benchmarks.benchmark_batch '/path/to/source.zip' --output data/silver/april-benchmark
```

The output directory contains partitioned Parquet, quarantine and run metrics.
Pass all input ZIPs in one invocation to deduplicate across those archives.

Publish a complete, reconciled Spark run to an initialized PostgreSQL warehouse
with `python -m src.batch.aggregates /path/to/spark-output` and `DATABASE_URL`
set for the batch writer. This atomically replaces compact trip inputs for
demand, routes, usage and weather. Include all months intended for the serving
dataset in the Spark run. The ZIP loader's detail-based views provide a
fallback before the first compact publication.

To benchmark on the same Bronze volume in a Linux container, use the retained
ZIP path printed by the trip loader:

```powershell
docker compose -f compose.yaml -f compose.spark.yaml --profile spark run --rm spark /data/trips/<archive-directory>/source.zip --output /data/silver/april-benchmark
docker compose run --rm batch python -m src.batch.aggregates /data/silver/april-benchmark
```

The Airflow overlay mounts shared GBFS Bronze read-only and keeps its
historical and weather job outputs in a separate writable volume.
