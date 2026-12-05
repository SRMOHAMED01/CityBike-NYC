# Deployment

Use Docker Compose from the repository root for local use and follow the README
for clean startup, additive schema migration and the isolated demo. Keep
credential files outside the repository and pass their paths at runtime.
PostgreSQL has no published host port. The dashboard database role has SELECT
access to its views and diagnostic datasets by default.

Optional Airflow and monitoring overlays expose their UI only on loopback.
Terraform defines an optional GCP deployment in a separate authorized project.
Review its permissions, networking and resource costs before provisioning.
