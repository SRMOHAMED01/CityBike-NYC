"""Run the same ZIP twice and reconcile accepted, duplicate and quarantined rows."""

import csv
import os
from io import StringIO
from uuid import uuid4
from zipfile import ZipFile

import psycopg
import pytest

from src.batch.trips import FIELDS, load_archive


def test_trip_loader_replay(tmp_path):
    dsn = os.environ.get("CITIFLOW_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("set CITIFLOW_TEST_DATABASE_URL to an initialized test database")

    prefix = uuid4().hex
    archive_path = tmp_path / "test.zip"
    content = StringIO()
    csv_rows = csv.writer(content)
    csv_rows.writerow(FIELDS)
    valid = [prefix, "classic_bike", "2026-04-06 07:00", "2026-04-06 07:10",
             "0001.01", "0002.02", "member"]
    csv_rows.writerows([valid, valid, [*valid[:-1], "invalid"]])
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("part1.csv", content.getvalue())

    identity = ("fixture", prefix, 1)
    with psycopg.connect(dsn) as db:
        with db.transaction(force_rollback=True):
            load_archive(db, archive_path, identity)
            load_archive(db, archive_path, identity)
            assert db.execute(
                """SELECT rows_read, rows_inserted, rows_rejected FROM bronze.trip_archive
                   WHERE (bucket, object_name, generation) = (%s, %s, %s)""", identity
            ).fetchone() == (3, 1, 1)
            assert db.execute(
                """SELECT csv_part, line_number FROM bronze.trip_reject
                   WHERE (bucket, object_name, generation) = (%s, %s, %s)""", identity
            ).fetchall() == [("part1.csv", 4)]
