"""Export low-cardinality PostgreSQL ingestion metrics for Prometheus."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/metrics":
            self.send_error(404)
            return
        try:
            with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as connection:
                connection.execute("SET TRANSACTION READ ONLY")
                connection.execute("SET LOCAL statement_timeout = '5s'")
                rows = connection.execute(
                    """SELECT endpoint, extract(epoch FROM last_acquired_at),
                              accepted_rows, rejected_rows, processing_p95_seconds_24h
                       FROM gold.platform_health"""
                ).fetchall()
        except psycopg.Error:
            self.send_error(503, "Database unavailable")
            return
        lines = [
            "# TYPE citiflow_gbfs_last_acquired_timestamp_seconds gauge",
            "# TYPE citiflow_gbfs_accepted_rows_total counter",
            "# TYPE citiflow_gbfs_rejected_rows_total counter",
            "# TYPE citiflow_gbfs_processing_p95_seconds_24h gauge",
        ]
        for endpoint, acquired, accepted, rejected, p95 in rows:
            labels = "{endpoint=" + json.dumps(endpoint) + "}"
            for metric, value in (
                ("last_acquired_timestamp_seconds", acquired),
                ("accepted_rows_total", accepted),
                ("rejected_rows_total", rejected),
                ("processing_p95_seconds_24h", p95),
            ):
                if value is not None:
                    lines.append(f"citiflow_gbfs_{metric}{labels} {value}")
        body = ("\n".join(lines) + "\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with ThreadingHTTPServer((os.getenv("METRICS_BIND_HOST", "127.0.0.1"), 9091),
                             MetricsHandler) as server:
        server.serve_forever()
