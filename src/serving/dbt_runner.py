"""Build and test an isolated dbt candidate, then publish serving aliases."""

import os
import subprocess
import sys
from uuid import uuid4
from pathlib import Path

import psycopg
from psycopg import sql


MODELS = (
    "live_board", "demand_patterns", "busiest_routes", "weather_impact",
    "lost_trips", "monthly_usage", "rebalancing", "platform_health",
)


def main() -> None:
    project = Path(__file__).resolve().parents[2] / "dbt"
    candidate = "gold_candidate_" + uuid4().hex
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        # Prevent a compact history replacement while dbt builds, tests and publishes it.
        db.execute("SELECT pg_advisory_xact_lock(48102941)")
        subprocess.run(
            [sys.executable, "-c", "from dbt.cli.main import cli; cli()",
             "build", "--project-dir", str(project), "--profiles-dir", str(project)],
            check=True, env={**os.environ, "DBT_SCHEMA": candidate},
        )
        # Swap every serving alias in one transaction after the candidate tests pass.
        for model in MODELS:
            name = "mart_" + model
            db.execute(sql.SQL("CREATE OR REPLACE VIEW {} AS SELECT * FROM {}").format(
                sql.Identifier("gold", name), sql.Identifier(candidate, name),
            ))


if __name__ == "__main__":
    main()
