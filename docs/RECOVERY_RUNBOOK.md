# Recovery runbook

## GBFS interruption

Check collector logs, database availability and the shared Bronze volume.
Acquisition writes an atomic JSON archive before waking the publication worker.
Publishing claims each archive and records its accepted and rejected counts in
the same transaction as Silver changes. A database recovery retries the raw
archives. For an explicit replay, run:

```sh
docker compose exec collector python -m src.speed.collector --replay
```

Compare manifest and status counts before and after replay. Preserve the raw
volume during recovery. A missing observation or stale station report limits
the period used for outage calculations.

## Historical failure

Check the source generation, ZIP integrity and the per-generation manifest.
The ZIP is retained under the Bronze directory; the database loader commits
its accepted records, rejected records and manifest atomically. Replay the
same authorized object to skip an already committed generation. A source
replacement with the same ride ID preserves the first committed record.

## Backup and restore

Use `pg_dump -Fc` for the PostgreSQL warehouse and retain the Bronze volume
separately. Copy or snapshot Bronze only after pending files have been closed.
Restore into a separate database and verify row counts, manifests and the
analytical fixture before switching serving traffic. Back up Airflow metadata
separately if orchestration is enabled.
