# Data model

| Dataset | Grain |
| --- | --- |
| Raw GBFS archive | One HTTP response by endpoint and acquisition instant |
| bronze.gbfs_load | One processed archive file |
| bronze.gbfs_reject | One invalid source row by archive and ordinal |
| silver.station | Latest station and regional metadata per GBFS station ID |
| silver.station_status | One station per acquired status snapshot |
| gold.live_board | Latest known status and estimated contiguous state duration per NYC station |
| bronze.trip_archive | One GCS ZIP object generation |
| silver.trip | One completed ride ID |

## Integration grains to validate

| Dataset | Grain and key |
| --- | --- |
| Station identity | Source system and station ID with a validity period. Resolved rows reference a canonical station key. |
| Hourly weather | Weather source, location and UTC hour. Keep historical and forecast records distinguishable. |
| Station interval | Canonical station and interval start in UTC. End is exclusive. Gaps and stale observations carry unknown state. |
| Historical demand profile | Canonical station, New York weekday and hour, with eligible observed hours as the denominator. |
| Estimated unmet demand | Canonical station and UTC hour intersecting an observed empty interval, with demand profile coverage. |
