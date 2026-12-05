"""Read current operational outputs from a finite orchestration task."""

import argparse
import os

import psycopg
from psycopg import sql


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", choices=["platform_health", "rebalancing"])
    args = parser.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute("SET TRANSACTION READ ONLY")
        db.execute("SET LOCAL statement_timeout = '30s'")
        rows = db.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier("gold", args.report)))
        for row in rows:
            print(row)


if __name__ == "__main__":
    main()
