"""Replay archived status snapshots with duplicates and invalid rows."""

import json
import os
from datetime import datetime, timezone
from uuid import uuid4

import psycopg
import pytest

from src.speed import collector


def test_status_replay(tmp_path, monkeypatch):
    dsn = os.environ.get("CITIFLOW_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("set CITIFLOW_TEST_DATABASE_URL to an initialized test database")
    station_id = uuid4().hex
    archive = tmp_path / "station_status" / "20260406T120000.000000Z.json"
    archive.parent.mkdir()
    monkeypatch.setattr(collector, "ROOT", tmp_path)
    report = {
        "station_id": station_id,
        "last_reported": int(datetime(2026, 4, 6, 12, tzinfo=timezone.utc).timestamp()),
        "num_bikes_available": 1,
        "num_ebikes_available": 1,
        "num_docks_available": 12,
        "is_installed": True,
        "is_renting": True,
        "is_returning": True,
    }
    payload = {"last_updated": report["last_reported"], "ttl": 60,
               "data": {"stations": [report, {**report, "num_ebikes_available": 2}]}}
    raw = json.dumps(payload).encode()
    archive.write_bytes(raw)
    with psycopg.connect(dsn) as db:
        with db.transaction(force_rollback=True):
            collector.replay(db)
            collector.replay(db)
            assert db.execute(
                "SELECT count(*) FROM silver.station_status WHERE station_id = %s",
                (station_id,),
            ).fetchone() == (1,)
            assert db.execute(
                """SELECT accepted, rejected, feed_ttl_seconds,
                          feed_updated_at IS NOT NULL AND silver_published_at IS NOT NULL
                   FROM bronze.gbfs_load WHERE archive = %s""",
                (archive.relative_to(tmp_path).as_posix(),),
            ).fetchone() == (1, 1, 60, True)
    assert archive.read_bytes() == raw
