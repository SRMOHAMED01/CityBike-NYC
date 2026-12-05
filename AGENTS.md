# CitiFlow Intelligence

Use the existing repository root for CitiFlow Intelligence. Review the working
tree and read [requirements](docs/REQUIREMENTS.md),
[architecture](docs/ARCHITECTURE.md), [decisions](docs/ADR.md),
[data model](docs/DATA_MODEL.md), [contracts](docs/DATA_CONTRACTS.md),
[business rules](docs/BUSINESS_RULES.md), and [roadmap](docs/ROADMAP.md)
before changing affected components. The official Artefact challenge governs
requirements and competition constraints. Verify open questions against it
when available.

## Architecture

- Keep the live GBFS collector independent of Airflow and the dashboard.
  Persist raw responses before database processing and support idempotent replay.
- Preserve historical ZIPs and weather responses in Bronze. Target Spark and
  partitioned Parquet for historical Silver after benchmarking a full month.
  Use PostgreSQL for live and weather Silver and compact historical aggregates.
- Use Airflow for finite jobs and replay, dbt for tested analytical models,
  and Streamlit for consuming published Gold data. Preserve the current Compose
  and Python entry points during incremental migration to `src/citiflow/`.
- Add directories as working components land. Prioritize live operations,
  demand intelligence, estimated lost trips, and usage analytics. Rebalancing
  and cloud infrastructure follow the core missions.

## Data and verification

- Keep station IDs as strings and reconcile historical and live IDs through a
  canonical station key. Track unresolved mappings explicitly and verify NYC
  eligibility with source metadata or geography.
- Store integration timestamps in UTC and use America/New_York for business
  time. Distinguish stale observations and unobserved intervals from valid
  empty or full states.
- Estimate unmet rental demand per hour segment as expected departures per
  hour times valid observed empty minutes divided by 60. Verify the brief's
  07:40–08:30 example yields 34 and publish estimation coverage.
- Keep raw inputs replayable, quarantine invalid records, and validate
  candidate marts before publication. Use small deterministic fixtures in CI.
- Keep credentials outside the repository. Use authorized access for real
  sources and obtain explicit authorization before Terraform apply or destroy.
- Run focused checks for each change and update the roadmap with verified
  results, open assumptions, and measured performance where relevant.
