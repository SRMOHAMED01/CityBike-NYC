# Analytical data dictionary

| Model | Grain | Important fields |
| --- | --- | --- |
| intermediate.station_mapping | Historical station ID | Canonical GBFS station key, match method or unresolved reason |
| gold.demand_patterns | Canonical station, ISO weekday, New York hour | Sample hours, average arrivals and departures |
| gold.busiest_routes | Historical origin and destination IDs, ordered | Accepted completed trips |
| gold.weather_impact | ISO weekday and New York hour | NYC rainy/dry sample counts and mean departures |
| gold.monthly_usage | New York month | Trips, bicycle type and membership counts, electric share, month-over-month change |
| gold.lost_trips | Canonical station and UTC hour | Monitoring, observed, empty and profiled minutes, estimated unmet demand |
| gold.rebalancing | Mutually matched donor and receiver | Suggested quantity and approximate straight-line distance |
| gold.platform_health | GBFS endpoint | Archive counts, latest acquisition, accepted and rejected rows |

Historical coverage reflects loaded records and the organizer's NYC trip scope.
The station demand profile uses station-days with at least one recorded
departure or arrival. It includes other eligible hours on those days as zeros
and excludes ambiguous autumn and nonexistent spring local hours. Weather uses
one NYC reference point and rain totals for the preceding hour.
