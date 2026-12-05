# CitiFlow Intelligence — jury presentation

## Executive message

CitiFlow turns bike-share inventory and trip history into operational and planning signals. It keeps live collection independent from scheduled analytics, preserves source responses for replay, and labels estimates and synthetic data so they are not confused with completed rides.

## Provisional scorecard

These are engineering estimates for the local prototype. The verified warehouse covers January through April 2026. Automated deployment is evaluated separately.

| Area | Estimate | Why |
| --- | ---: | --- |
| Live station operations | 8.5/10 | Freshness-aware states, map, inventory totals, and 2,402 stations in the previously inspected live dataset; freshness still varies. |
| Demand and weather | 8.5/10 | Station-hour profiles, directional routes, and comparable rainy/dry hours have deterministic and real-data evidence. |
| Estimated unmet trips | 8.0/10 | The 34-trip boundary example is exact and coverage is displayed; the real estimate remains a model, not ground truth. |
| Usage over time | 7.0/10 | Monthly volume, growth, e-bike share, coverage gaps, and an honest live activity proxy now render. Full-season real history is not loaded, so same-season comparison is unavailable. |
| Observability and recovery | 8.0/10 | Raw-first capture, independent retry worker, replay tests, and tested alert rules exist; sustained production SLO measurement remains open. |
| Docker, CI, and Airflow | 8.5/10 | The clean Airflow build, all six DAG imports, and a real dbt DAG task were verified locally; GitHub Actions passed on the latest pushed SHA. |
| CD / deployment | 3.0/10 | No deployment workflow or target environment is configured. Terraform was validated but not applied. |

**Overall prototype readiness: 7.8/10.** The product missions are strong; the score is held below 8 by incomplete historical coverage and the absence of CD. Do not claim every category is at least 8 until those gaps are closed and re-verified.

## 12-minute presentation plan

| Time | Slide / demo | Main point | Evidence to show |
| --- | --- | --- | --- |
| 0:00–0:45 | The operational problem | Empty/full stations are actionable only when state age and observation quality are visible. | Define the dispatcher’s decision in one sentence. |
| 0:45–1:45 | Product walkthrough | One board for operations; separate analysis pages for demand, unmet trips, usage, rebalancing, and platform health. | Open the synthetic banner and explain why it is shown. |
| 1:45–3:00 | Architecture | GBFS collector → raw Bronze → PostgreSQL Silver → tested Gold → Streamlit. GCS ZIPs/Spark and Open-Meteo are finite batch paths; Airflow schedules those jobs, not the collector. | Show the [architecture diagram](ARCHITECTURE.md). |
| 3:00–4:00 | Data model and quality | State snapshots, rides, station mapping, and weather have explicit grains and timestamps. Unknown/stale periods are not treated as valid zero demand. | Explain one station-status row and one historical ride row. |
| 4:00–5:15 | Live operations | Show state, freshness, observed duration, inventory, and map. | In the current isolated synthetic run: 2 stations, 1 empty, 1 full, 0 stale; 10 classic bikes, 8 e-bikes, 20 docks. These are fixture values, not city totals. |
| 5:15–6:15 | Demand intelligence | Explain hourly weekday profiles, directional routes, and comparable rainy/dry hours. | Use the station selector and show the synthetic heatmap, route, and weather comparison; state that real coverage depends on linked stations. |
| 6:15–7:15 | Estimated unmet demand | This is an estimate based on historical departures during observed empty intervals, not a count of lost riders. | Walk through the brief’s fixture: 20 minutes at 12 trips/hour plus 30 minutes at 60 trips/hour = 34. Show coverage beside the estimate. |
| 7:15–8:15 | Usage over time | Monthly trips and e-bike share are separate measures; loaded-month gaps are surfaced. Live inventory decreases are only an activity proxy. | Current synthetic fixture: 10 trips in October and 12 in November (+20%); latest e-bike share is 50%. The same-season comparison correctly says there is no comparable sample. Do not present this as the real trend. |
| 8:15–9:00 | Rebalancing | Suggestions apply fresh inventory, historical demand, proximity, and a two-bike donor reserve. They are decision support, not dispatch commands. | Current synthetic example: move 14 bikes from Demo station B to A, about 0.85 km. |
| 9:00–10:00 | Reliability and health | Raw capture continues if PostgreSQL is unavailable; publication retries and replay are idempotent. Alert rules cover missing/stale feeds and slow publication. | Show the health tabs; synthetic GBFS P95 is 2 seconds and rejects are zero. Label both as fixture measurements. |
| 10:00–11:00 | Verification and trade-offs | Deterministic fixtures, dbt tests, CI, security checks, and Airflow task verification reduce regression risk. | State the latest pushed commit’s GitHub Actions result accurately; disclose that CI exists but automated deployment (CD) is not configured. |
| 11:00–12:00 | Limitations and close | The next gate is complete historical coverage, seasonal validation, and sustained live SLO measurement. | Close with the decision this platform enables and the next measurable milestone. |

### 8-minute fallback

Keep the problem, architecture, live board, 34-trip example, one usage trend, health evidence, and limitations. Skip detailed schema discussion and the rebalancing walkthrough unless asked.

## Demo runbook

1. Start from the repository root and verify the Compose stack and health checks before the jury arrives. Do not delete database volumes.
2. For a credential-free demo, use the separate `citiflow-demo` Compose project and seed [the synthetic fixture](../sql/demo.sql). Keep the `Synthetic demo data` banner visible.
3. Open the pages in this order: live board → demand intelligence → lost trips → usage analytics → rebalancing → platform health. Keep the 34-trip example ready as a deterministic calculation, not as a live observed result.
4. If showing real data, verify the loaded archive range, latest collector timestamp, station mapping coverage, and freshness immediately before the presentation. Do not combine real-data counts with synthetic fixture KPIs.
5. Keep a fallback: screenshots/exported CSVs from a verified run and the SQL fixture outputs. If the source feed or network fails, explain the last successful observation time rather than hiding staleness.

## Verified results and caveats

- The verified four-month real-data run published 9,841,693 trips for January–April 2026. The Spark manifest recorded zero rejects, zero duplicates, and 266 rows outside the reporting period. April had 3,860,371 trips, up 31.07% from March. Reconfirm the database and archive range before quoting these figures.
- The project notes a previous lost-trip run of 45 estimated trips at 77.7% coverage. This is a dataset/window-specific estimate, not a citywide actual count.
- Use the GitHub Actions results for the commit selected for the demonstration.
- Current GitHub workflows validate/build/test; there is no deployment target or CD workflow. Terraform validation is not a cloud deployment.
- The synthetic demo and real-data verification run use separate Compose projects. Use `docker compose port dashboard 8501` with the options for the chosen project to find its port. For an existing database volume, follow the [README’s additive migration procedure](../README.md#existing-database-volumes).
- Full ten-month historical publication, a same-season comparison with today, full-day collection, and production SLOs remain open. The dashboard should say “no comparable data” when there is no valid baseline.

## Likely jury questions and concise answers

### Mission and impact

**What problem are you solving?**  We help operators find fresh empty/full stations and help planners understand where and when demand is concentrated. The historical analysis and live inventory answer different questions.

**Who is the user?**  The live board is for an operations dispatcher; demand, usage, weather, and rebalancing views are for analysts and operations planners.

**What is the key outcome?**  A dispatcher gets a station state and its freshness; planners get explainable demand and shortage estimates with coverage shown.

### Data and methodology

**What does “empty” mean?**  The station is installed, open for renting, and has zero available bikes. “Full” means it is open for returns and has zero available docks. Both can apply at once.

**How do you know the state is still valid?**  We compare acquisition time and the station’s `last_reported`; stale reports and gaps over three minutes break the observed interval.

**How are lost trips estimated?**  For each New York hour segment, multiply the historical station departure rate by supported empty minutes divided by 60, then sum segments. A profile is not extrapolated across an unobserved outage.

**Why does the 07:40–08:30 example equal 34?**  The first 20 minutes contribute 12 × 20/60 = 4; the next 30 contribute 60 × 30/60 = 30; total 34.

**Is that 34 actual lost customers?**  No. It is an explainable expected-demand estimate. The coverage and profile availability are reported so the audience can judge its support.

**How do trips map to live stations?**  We use station metadata and short names when the match is unique and the station is in an eligible NYC region. Ambiguous, outside-region, or unresolved IDs stay explicit instead of being silently merged.

**How do you handle daylight-saving changes?**  Integrations are timestamped in UTC; business profiles use America/New_York. Ambiguous local historical hours without an offset are excluded from profile denominators.

**Does rain cause lower ridership?**  The page shows an association across comparable hours, not causation. It does not control for every confounder such as holidays or service disruptions.

**Can inventory changes count rides today?**  No. Net bike decreases can reflect rentals, returns, rebalancing, or other operations. The page labels this as an activity proxy.

### Architecture and reliability

**Why is the GBFS collector outside Airflow?**  A continuously polling process should keep archiving during scheduler or database outages. Airflow is for finite, retryable batch/replay jobs.

**What happens if PostgreSQL is down?**  The response is archived first. A separate publisher retries with backoff and replays pending archives when the database returns; unique archive identities prevent duplicate publication.

**Why keep raw Bronze data?**  It preserves source evidence and supports replay after parser, schema, or database failures.

**Why PostgreSQL, Spark, dbt, and Airflow?**  PostgreSQL serves live operations and compact marts; Spark handles larger historical ZIP batches; dbt tests candidate analytical views; Airflow schedules finite jobs. Each tool has a bounded role.

**How do you prevent a bad analytical release?**  dbt builds candidate views, runs grain/data tests, and switches serving aliases transactionally only after validation.

**What does P95 mean here?**  GBFS processing P95 is the acquisition-to-Silver publication delay among processed snapshots in the last 24 hours. It is not end-user page latency and does not include every failed HTTP attempt.

**Are alerts tested?**  Prometheus rule tests cover missing/stale status data, delayed publication, threshold timing, and recovery. A rule test verifies alert logic, not that an on-call notification service is configured.

### Evaluation, security, and limitations

**What do your tests prove?**  Deterministic SQL/Python fixtures verify business rules, reconciliation, replay, and model grain. They do not prove full-year coverage or production-scale latency.

**What is the biggest current limitation?**  Only a subset of the available monthly history has been published for the real-data demo. The seasonal baseline can be empty, and we show that absence rather than inventing a comparison.

**Is CI/CD complete?**  CI builds and tests the project on pushes and pull requests. There is no CD deployment because no target environment, release policy, or deployment credentials have been configured.

**Has Terraform deployed anything?**  No. Formatting, initialization, and validation passed; no cloud resources were applied.

**How are credentials protected?**  Credentials stay outside the repository and are mounted/read from environment at runtime. The dashboard uses a read-only database role.

**What would you do next?**  Publish and reconcile the remaining eligible monthly archives, measure station mapping and full-day freshness, validate seasonal comparisons, and only then set production SLOs or enable a deployment target.

## Presenter’s answer pattern

For questions beyond the verified evidence, answer in this order: **what we measured → what the number means → what it does not mean → the next validation**. Do not guess missing rates, full-year totals, live completed trips, or cloud deployment status.
