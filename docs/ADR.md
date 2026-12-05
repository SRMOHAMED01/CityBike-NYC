# Architecture decisions

- Run the GBFS collector independently of scheduling and serving. Persist the response before touching PostgreSQL.
- Use PostgreSQL views for the first live board. The target uses dbt for analytical marts and their publication checks.
- Carry forward the locally tested ZIP-to-PostgreSQL loader as a bootstrap path. Adopt Spark and Parquet for historical scale after a measured comparison.
- Use the official GBFS index and its region feed. Include NYC District and Bronx and exclude unclassified regions from the board pending a geographic definition.

- Optimize for the six-hour demo with one repeatable local path. Keep the
  current PostgreSQL and Streamlit entry points and introduce Spark only after
  measuring a full month. Integrate Airflow and dbt with working jobs, with
  cloud provisioning and monitoring following the core missions.
- Reuse the preparation prototype's raw retention, idempotent replay and
  dispatcher-oriented output. Use the starter archive's small fixture and
  startup verification approach. CitiFlow's GBFS poller and PostgreSQL serving
  path already cover the roles that would otherwise require a broker and API.

A PostgreSQL publication transaction replaces compact history only after the
monthly and hourly totals match the Spark accepted-trip count. Existing
detail-based serving views remain active before the first compact publication.
A candidate run must include every month intended for its serving dataset.
