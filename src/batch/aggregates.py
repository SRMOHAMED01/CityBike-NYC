"""Replace compact analytical inputs from a complete, reconciled Spark run."""

import argparse
import csv
import json
import os
from pathlib import Path

import psycopg
from psycopg import sql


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
    manifest = json.loads((dataset / "run.json").read_text(encoding="utf-8"))
    expected = int(manifest["rows_published"])
    rows_read = manifest.get("rows_read")
    rejected = manifest.get("rows_rejected")
    duplicates = manifest.get("duplicate_ride_ids")
    outside = manifest.get("out_of_period", 0 if rows_read is not None else None)
    if rows_read is not None and (
        rejected is None or duplicates is None or min(rejected, duplicates, outside) < 0
        or rows_read != expected + rejected + duplicates + outside
    ):
        raise ValueError("Spark manifest failed input-count reconciliation")
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(48102941)")
        # DELETE preserves concurrent readers' MVCC snapshots until the replacement commits.
        for folder, (table, columns) in TABLES.items():
            files = sorted((dataset / folder).glob("part-*.csv"))
            if not files:
                raise ValueError(f"No Spark CSV parts found in {folder}")
            target = sql.Identifier("silver", table)
            db.execute(sql.SQL("DELETE FROM {}").format(target))
            statement = sql.SQL("COPY {} ({}) FROM STDIN").format(
                target, sql.SQL(", ").join(map(sql.Identifier, columns))
            )
            with db.cursor().copy(statement) as copy:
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
            INSERT INTO silver.historical_batch
                (rows_published, rows_read, rows_rejected, duplicate_ride_ids, out_of_period,
                 elapsed_seconds)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (singleton) DO UPDATE
            SET loaded_at = now(), rows_published = excluded.rows_published,
                rows_read = excluded.rows_read, rows_rejected = excluded.rows_rejected,
                duplicate_ride_ids = excluded.duplicate_ride_ids,
                out_of_period = excluded.out_of_period, elapsed_seconds = excluded.elapsed_seconds
        """, (expected, rows_read, rejected, duplicates, outside, manifest.get("elapsed_seconds")))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        load_aggregates(db, args.dataset)


if __name__ == "__main__":
    main()
