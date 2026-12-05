"""Summarize measured source-to-collection age from stored status observations."""

import argparse
import json
import os
from datetime import timedelta

import psycopg
from psycopg.rows import dict_row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=int, default=24)
    args = parser.parse_args()
    if args.hours < 1:
        parser.error("--hours must be positive")
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as db:
        report = db.execute(
            """
            WITH ages AS (
                SELECT extract(epoch FROM acquired_at - last_reported) AS seconds
                FROM silver.station_status
                WHERE acquired_at >= now() - %s AND last_reported <= acquired_at
            )
            SELECT count(*) AS observations,
                   percentile_cont(0.50) WITHIN GROUP (ORDER BY seconds) AS p50_seconds,
                   percentile_cont(0.95) WITHIN GROUP (ORDER BY seconds) AS p95_seconds,
                   max(seconds) AS max_seconds FROM ages
            """,
            (timedelta(hours=args.hours),),
        ).fetchone()
    print(json.dumps(report, default=str))


if __name__ == "__main__":
    main()
