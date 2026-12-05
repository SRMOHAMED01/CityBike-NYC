"""Replace compact analytical inputs from a complete, reconciled Spark run."""

import argparse
import csv
import json
import os
from pathlib import Path

import psycopg


TABLES = {
    "hours": (
        "historical_hour", ("source_id", "hour_local", "departures", "arrivals"),
    ),
    "routes": (
        "historical_route", ("origin_id", "destination_id", "trips"),
    ),
    "months": (
        "historical_month", ("month", "trips", "electric_trips", "classic_trips",
                             "member_trips", "casual_trips"),
    ),
}


def load_aggregates(db: psycopg.Connection, dataset: Path) -> None:
    expected = int(json.loads((dataset / "run.json").read_text(encoding="utf-8"))["rows_published"])
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(48102941)")
        # DELETE preserves concurrent readers' MVCC snapshots until the replacement commits.
        for folder, (table, columns) in TABLES.items():
            files = sorted((dataset / folder).glob("part-*.csv"))
            if not files:
                raise ValueError(f"No Spark CSV parts found in {folder}")
            db.execute(f"DELETE FROM silver.{table}")
            with db.cursor().copy(f"COPY silver.{table} ({', '.join(columns)}) FROM STDIN") as copy:
                for path in files:
                    with path.open(encoding="utf-8", newline="") as stream:
                        records = csv.reader(stream)
                        if tuple(next(records, ())) != columns:
                            raise ValueError(f"Unexpected aggregate headers: {path}")
                        for record in records:
                            copy.write_row([field or None for field in record])

        months = db.execute("""
            SELECT sum(trips), bool_and(electric_trips + classic_trips = trips
                                         AND member_trips + casual_trips = trips)
            FROM silver.historical_month
        """).fetchone()
        hours = db.execute("""
            SELECT sum(departures), sum(arrivals) FROM silver.historical_hour
        """).fetchone()
        routes = db.execute("SELECT coalesce(sum(trips), 0) FROM silver.historical_route").fetchone()
        if months != (expected, True) or hours != (expected, expected) or routes[0] > expected:
            raise ValueError("Spark aggregates failed trip-count reconciliation")
        db.execute("""
            INSERT INTO silver.historical_batch (rows_published) VALUES (%s)
            ON CONFLICT (singleton) DO UPDATE
            SET loaded_at = now(), rows_published = excluded.rows_published
        """, (expected,))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        load_aggregates(db, args.dataset)


if __name__ == "__main__":
    main()
