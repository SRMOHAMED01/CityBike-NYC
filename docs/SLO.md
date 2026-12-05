# Service objectives

| Indicator | Target | Current evidence |
| --- | --- | --- |
| Processing latency p95 | At most 10 s | Requires collection and publication timestamps per batch. |
| End-to-end latency p95 | At most 120 s with a healthy source | The benchmark reports source-to-collection age only. |
| Station observation coverage | At least 95% | Hourly marts expose observed minutes over the monitoring window. |
| Profile coverage | At least 95% | Dashboard exposes the share of observed empty minutes with a demand profile. |
| Source freshness | Status snapshot within 180 s | Prometheus alert and live board freshness signal. |
| Published duplicate keys | Zero | Fixture and dbt grain tests. |

Compute latency and coverage on real runs before reporting any target as met.

The polling and publication loops run independently. On publication failure,
the worker waits with backoff and retries the archive manifest scan. Per-archive
processing p95 covers acquisition to Silver publication recorded just before
commit, including replay delay for archived snapshots received in the last
24 hours. It does not represent dashboard response time.
