# Roadmap

1. Deliver and verify GBFS → raw archive → PostgreSQL → live dashboard. Check retries, replay and outage gaps.
2. Obtain the GCS path, inspect a real ZIP and benchmark Spark. Add hourly weather. Confirm the station identity bridge and its coverage.
3. Schedule batch workflows in Airflow and publish tested dbt marts for demand, routes, weather and monthly usage.
4. Estimate lost trips only where outage and demand coverage are sufficient. Validate on examples and expose uncertainty.
5. Verify clean-machine startup, measure latency and add alerts. Add Terraform and rebalancing after the core demo passes.

## GCS connectivity

- Read-only listing with the configured service account returned at least one object from gs://dbtaquila-bikeshare-history. The requested gs://dbtaquila-bikeshare-history5 returned HTTP 404.

## Phase gates

| Phase | Gate | Status |
| --- | --- | --- |
| 0. Requirements | Reconcile the organizer PDF and profile the first archive | Brief reviewed, all four April CSV headers verified. Eligibility and station mapping coverage remain open. |
| 1. Foundation | Initialize PostgreSQL, pass the deterministic live-board fixture and verify a clean Compose launch | Compose and CI definitions present. Verify runtime separately from static checks. |
| 2. Speed layer | Verify Bronze retention, transactional Silver, duplicate replay and recovery after a database outage | Acquisition and replay exist. Recovery under backlog and live latency require testing. |
| 3. Batch layer | Measure a complete April archive and reconcile accepted, duplicate and rejected rows | Headers verified by range reads. No full-month benchmark recorded. |
| 4–7. Model, scheduling, analytics and missions | Verify shared station/time keys, then orchestrate and publish the four testable missions | Weather and trip loaders exist. Cross-source publication and mission checks remain open. |
| 8–13. Reliability through delivery | Verify recovery and monitoring, complete the dashboard, validate delivery infrastructure and rehearse from a clean machine | Pending. Rebalancing and cloud provisioning follow the core demo. |

The critical path is live retention plus a representative historical load,
followed by station/time reconciliation, weather integration, and validated
mission outputs.

## Verified baseline

- Native PostgreSQL 19 applied the schema and passed the live-board SQL fixture.
  The fixture covers a collection gap, a stale station report breaking an empty
  run, and the transition to full. Reapplying the schema on the same test
  database also succeeded.
- Python source compilation passed with Python 3.14.7. Java 21 and 16 logical
  processors were visible, with 48,811,302,912 free bytes on C: at inspection.
- Docker was unavailable in this session. Compose startup, the PostgreSQL 17
  container run, recovery under backlog and live latency remain unverified.

## Verified expansion

- PostgreSQL integration fixtures exercise the 34-trip estimate, missing demand
  profiles, zero-departure hours, weather alignment, trip ZIP replay and
  quarantine, GBFS replay, and compact history publication with rollback on
  failed reconciliation.
- Streamlit serves the live board, demand, estimated losses, usage, rebalancing
  and platform health. The synthetic mode uses a separate Compose project.
- The collector's database publication runs in a separate worker, so waiting
  for PostgreSQL does not suspend acquisition. Per-archive metadata records
  source update time, TTL, raw file write time and Silver publication time.
- The dbt job builds eight candidate views and checks nine SQL assertions before
  switching the serving aliases in one PostgreSQL transaction. The dashboard
  defaults to the bootstrap SQL views, which remain current as source tables
  change. Candidate tests verify the model definitions at build time.
- Local Spark processing writes partitioned ride data, quarantine and compact
  analytical inputs. The native Windows Parquet fixture needs supported Hadoop
  native libraries. Linux CI has a synthetic Spark test. The original April
  header check remains the only organizer archive measurement.
- Compose overlays define Airflow, Prometheus and Grafana. Their container
  startup and Airflow DAG imports still require validation on a Docker host.

- Terraform 1.11.4 passed formatting, local initialization and validation with
  the locked Google provider. No resources were provisioned.
- Native dbt completed eight models and nine tests. All six Streamlit entry
  points passed a synthetic database smoke test using the dashboard role.

Final native checks reported six Python tests passed and one Spark test skipped.
PostgreSQL also passed the live-board and analytical SQL fixtures. The
dashboard smoke test exercised the read-only database role on all six pages.
No Compose workload or competition data backfill was started during those
checks. Full-month timings, real station mapping coverage, cross-source
reconciliation on organizer data and long-running outage tests remain open.

The pre-push checks reran Ruff, Python compilation, the PostgreSQL SQL
fixtures, and the Python suite. Six tests passed and the Linux Spark fixture
was skipped on this Windows host.

## Real-data demo and pipeline health

- The organizer bucket listed 10 ZIPs and allowed a range read. The isolated
  Compose demo published 6,805,691 March–April trips after excluding 433
  February rows outside the selected reporting period. April had 3,860,371
  trips, up 31.07% from March. The two-archive Spark validation reported
  6,806,124 input rows, zero rejects and zero duplicate ride IDs.
- The dashboard reports the two batch processes and the continuous GBFS
  stream separately. The Spark publication transaction reconciles and exposes
  available manifest counters. The PostgreSQL integration fixture confirms
  the published counters and rollback on reconciliation failures.
- All six Streamlit pages passed on the two-month dataset. Loading the demand
  profile only for the selected station reduced the observed page time from
  a 15-second statement timeout to 3.4 seconds. Lost Trips completed in
  16.1 seconds with a 45-second statement limit for that query.
- Full ten-month coverage, an observed seasonal comparison with today's
  trip activity, and continuous full-day collection remain to be verified.
