"""Reconcile and roll back a compact aggregate candidate."""

import json
import os

import psycopg
import pytest

from src.batch.aggregates import load_aggregates


def test_publish_compact_batch(tmp_path):
    dsn = os.environ.get("CITIFLOW_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("set CITIFLOW_TEST_DATABASE_URL to an initialized test database")

    summaries = {
        "hours": "source_id,hour_local,departures,arrivals\n0001.01,2026-04-06 07:00,2,2\n",
        "routes": "origin_id,destination_id,trips\n0001.01,0001.01,2\n",
        "months": "month,trips,electric_trips,classic_trips,member_trips,casual_trips\n2026-04-01,2,1,1,1,1\n",
    }
    for folder, content in summaries.items():
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "part-000.csv").write_text(content, encoding="utf-8")
    manifest = tmp_path / "run.json"
    manifest.write_text(json.dumps({
        "rows_read": 5, "rows_published": 2, "rows_rejected": 1,
        "duplicate_ride_ids": 1, "out_of_period": 1, "elapsed_seconds": 0.5,
    }), encoding="utf-8")
    with psycopg.connect(dsn) as db:
        with db.transaction(force_rollback=True):
            load_aggregates(db, tmp_path)
            assert db.execute("SELECT trips FROM gold.monthly_usage").fetchall() == [(2,)]
            assert db.execute("SELECT trips FROM gold.busiest_routes").fetchall() == [(2,)]
            assert db.execute("""
                SELECT rows_read, rows_published, rows_rejected, duplicate_ride_ids,
                       out_of_period, elapsed_seconds
                FROM gold.historical_publication_health
            """).fetchone() == (5, 2, 1, 1, 1, 0.5)
            manifest.write_text(json.dumps({"rows_published": 3}), encoding="utf-8")
            with pytest.raises(ValueError, match="reconciliation"):
                load_aggregates(db, tmp_path)
            assert db.execute("SELECT rows_published FROM silver.historical_batch").fetchone() == (2,)
