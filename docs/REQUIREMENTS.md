# Requirements

Collect real GBFS data continuously, archive source responses, and show availability, empty/full duration and freshness. Join historical trips and hourly weather for demand intelligence, estimated lost trips and monthly usage. Support repeatable loads, a local Compose launch, and a jury demonstration.

The official challenge is the source of the business requirements. The master brief provides the target stack. The organizer bucket is gs://dbtaquila-bikeshare-history. Direct object listing and reads work with the supplied credential. Project-level bucket discovery returned 403.

The host has 16 logical processors, approximately 16 GiB RAM, Java 21 and a Docker engine with approximately 7.6 GiB RAM. Benchmark Spark before relying on it for the demo.

## Official brief and acceptance

The five-page organizer brief specifies a six-hour challenge and leaves the
implementation stack open. It asks for continuous raw live capture, repeatable
history and weather loads, source integration, an explainable model, usable
results, and startup from the repository and README on a jury machine.

| Mission | Acceptance evidence |
| --- | --- |
| Live operations | Dispatcher can identify fresh NYC empty/full stations and supported durations. Fixtures exercise gaps and transitions. |
| Demand patterns | Station departures by weekday and hour, directional routes, and rainy/dry comparison with comparable time periods. |
| Estimated lost trips | Station and daily estimates reconcile to hourly slices. The 07:40–08:30 fixture returns 34 and missing coverage is visible. |
| Usage over time | Monthly ridership and e-bike share reconcile to accepted history. Any comparison with today identifies its baseline and measurement. |

The brief prioritizes a few reliable missions and permits teams to choose their
order. CitiFlow targets all four incrementally. Airflow, Spark, dbt, Terraform
and monitoring are project choices. The jury expects one GitHub repository per
team and a 10–15 minute presentation covering architecture, table grain, live
results and trade-offs.

The PDF cover and invitation show different event dates. The brief and
accompanying email leave AI assistance and pre-event implementation and
collection rules unspecified. Confirm the organizer's event timing and any
additional rules before relying on this work for competition submission.
