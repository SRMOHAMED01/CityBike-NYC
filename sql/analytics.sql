CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS intermediate;

CREATE OR REPLACE VIEW intermediate.historical_hour AS
WITH events AS (
    -- Use detail only before activation of a reconciled compact history run.
    SELECT start_station_id AS source_id, started_at_local AS event_at, true AS departure
    FROM silver.trip WHERE NOT EXISTS (SELECT 1 FROM silver.historical_batch)
    UNION ALL
    SELECT end_station_id, ended_at_local, false FROM silver.trip
    WHERE NOT EXISTS (SELECT 1 FROM silver.historical_batch)
)
SELECT source_id, date_trunc('hour', event_at) AS hour_local,
       count(*) FILTER (WHERE departure) AS departures,
       count(*) FILTER (WHERE NOT departure) AS arrivals
FROM events GROUP BY 1, 2
UNION ALL
SELECT source_id, hour_local, departures, arrivals FROM silver.historical_hour;

CREATE OR REPLACE VIEW intermediate.station_mapping AS
WITH historical AS (
    SELECT DISTINCT source_id FROM intermediate.historical_hour WHERE source_id IS NOT NULL
),
candidates AS (
    SELECT s.station_id AS station_key, s.short_name, r.name IN ('NYC District', 'Bronx') AS nyc
    FROM silver.station s LEFT JOIN silver.region r USING (region_id)
),
matches AS (
    SELECT h.source_id, c.station_key, c.nyc
    FROM historical h JOIN candidates c ON c.short_name = h.source_id
)
SELECT h.source_id,
       -- An ambiguous or non-NYC match keeps the source ID but leaves the canonical key null.
       CASE WHEN count(m.station_key) = 1 AND bool_and(m.nyc)
            THEN min(m.station_key) END AS station_key,
       CASE WHEN count(m.station_key) > 1 THEN 'ambiguous'
            WHEN count(m.station_key) = 1 AND bool_and(m.nyc) THEN 'short_name'
            WHEN count(m.station_key) = 1 THEN 'outside_or_unknown_region'
            ELSE 'unresolved' END AS method
FROM historical h LEFT JOIN matches m USING (source_id)
GROUP BY h.source_id;

CREATE OR REPLACE VIEW gold.demand_patterns AS
WITH mapped AS (
    SELECT station_key, hour_local, sum(departures) AS departures, sum(arrivals) AS arrivals
    FROM intermediate.historical_hour JOIN intermediate.station_mapping USING (source_id)
    WHERE station_key IS NOT NULL GROUP BY 1, 2
),
active_days AS (
    -- Count zero-trip hours only on days with evidence that the station was active.
    SELECT DISTINCT station_key, hour_local::date AS service_date FROM mapped
),
day_counts AS (
    SELECT station_key, extract(isodow FROM service_date)::integer AS weekday,
           count(*) AS days
    FROM active_days GROUP BY 1, 2
),
transition_days AS (
    SELECT station_key, service_date
    FROM active_days
    WHERE ((service_date + 1)::timestamp AT TIME ZONE 'America/New_York')
        - (service_date::timestamp AT TIME ZONE 'America/New_York') <> interval '24 hours'
),
invalid_hours AS (
    SELECT station_key, local.hour_local
    FROM transition_days CROSS JOIN generate_series(0, 23) AS hour(h)
    CROSS JOIN LATERAL (SELECT service_date + make_interval(hours => h) AS hour_local) local
    -- The CSV source has no UTC offsets for skipped or repeated local hours.
    WHERE (local.hour_local AT TIME ZONE 'America/New_York')
              AT TIME ZONE 'America/New_York' <> local.hour_local
       OR ((local.hour_local AT TIME ZONE 'America/New_York') - interval '1 hour')
              AT TIME ZONE 'America/New_York' = local.hour_local
),
exclusions AS (
    SELECT station_key, extract(isodow FROM hour_local)::integer AS weekday,
           extract(hour FROM hour_local)::integer AS hour, count(*) AS excluded
    FROM invalid_hours GROUP BY 1, 2, 3
),
totals AS (
    SELECT station_key, extract(isodow FROM hour_local)::integer AS weekday,
           extract(hour FROM hour_local)::integer AS hour,
           sum(departures) AS departures, sum(arrivals) AS arrivals
    FROM mapped
    WHERE NOT EXISTS (
        SELECT FROM invalid_hours WHERE invalid_hours.station_key = mapped.station_key
                                   AND invalid_hours.hour_local = mapped.hour_local
    )
    GROUP BY 1, 2, 3
),
eligible AS (
    SELECT days.station_key, days.weekday, hour.hour, days.days - coalesce(excluded, 0) AS sample_hours
    FROM day_counts days CROSS JOIN generate_series(0, 23) AS hour(hour)
    LEFT JOIN exclusions USING (station_key, weekday, hour)
)
SELECT station_key, weekday, hour, sample_hours,
       coalesce(departures, 0)::numeric / sample_hours AS departures_per_hour,
       coalesce(arrivals, 0)::numeric / sample_hours AS arrivals_per_hour
FROM eligible LEFT JOIN totals USING (station_key, weekday, hour)
WHERE sample_hours > 0;

CREATE OR REPLACE VIEW gold.busiest_routes AS
SELECT start_station_id AS origin_id, end_station_id AS destination_id, count(*) AS trips
FROM silver.trip
WHERE start_station_id IS NOT NULL AND end_station_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM silver.historical_batch)
GROUP BY 1, 2
UNION ALL
SELECT origin_id, destination_id, trips FROM silver.historical_route;

CREATE OR REPLACE VIEW gold.monthly_usage AS
WITH monthly AS (
    SELECT date_trunc('month', started_at_local)::date AS month, count(*) AS trips,
           count(*) FILTER (WHERE rideable_type = 'electric_bike') AS electric_trips,
           count(*) FILTER (WHERE rideable_type = 'classic_bike') AS classic_trips,
           count(*) FILTER (WHERE member_casual = 'member') AS member_trips,
           count(*) FILTER (WHERE member_casual = 'casual') AS casual_trips
    FROM silver.trip WHERE NOT EXISTS (SELECT 1 FROM silver.historical_batch) GROUP BY 1
    UNION ALL
    SELECT month, trips, electric_trips, classic_trips, member_trips, casual_trips
    FROM silver.historical_month
)
SELECT current_month.*, current_month.electric_trips::numeric / current_month.trips AS electric_share,
       current_month.trips::numeric / previous_month.trips - 1 AS monthly_growth
FROM monthly current_month
LEFT JOIN monthly previous_month
    ON previous_month.month = current_month.month - interval '1 month';

CREATE OR REPLACE VIEW gold.weather_impact AS
WITH trips AS (
    SELECT hour_local AS local_hour, sum(departures)::bigint AS departures
    FROM intermediate.historical_hour GROUP BY 1 HAVING sum(departures) > 0
),
hours AS (
    -- Open-Meteo's rain total is labeled with the end of the accumulation hour.
    SELECT hour_utc - interval '1 hour' AS start_utc,
           (hour_utc - interval '1 hour') AT TIME ZONE 'America/New_York' AS local_hour,
           rain_mm, snowfall_cm
    FROM silver.weather_hour WHERE source = 'historical'
),
eligible AS (
    SELECT *, count(*) OVER (PARTITION BY local_hour) AS utc_hour_count FROM hours
)
SELECT extract(isodow FROM local_hour)::integer AS weekday,
       extract(hour FROM local_hour)::integer AS hour,
       count(*) FILTER (WHERE rain_mm > 0) AS rainy_hours,
       count(*) FILTER (WHERE rain_mm = 0) AS dry_hours,
       avg(departures) FILTER (WHERE rain_mm > 0) AS rainy_departures,
       avg(departures) FILTER (WHERE rain_mm = 0) AS dry_departures
FROM trips JOIN eligible USING (local_hour)
WHERE utc_hour_count = 1
  AND (start_utc - interval '1 hour') AT TIME ZONE 'America/New_York' <> local_hour
  AND (start_utc + interval '1 hour') AT TIME ZONE 'America/New_York' <> local_hour
  AND snowfall_cm = 0 AND rain_mm >= 0
GROUP BY 1, 2;

CREATE OR REPLACE VIEW intermediate.station_intervals AS
WITH reports AS (
    SELECT station_id AS station_key, acquired_at AS starts_at, last_reported, state,
           lead(acquired_at) OVER station AS ends_at,
           lead(last_reported) OVER station AS next_reported,
           lead(state) OVER station AS next_state
    FROM silver.station_status
    WINDOW station AS (PARTITION BY station_id ORDER BY acquired_at)
)
SELECT station_key, starts_at, ends_at,
       -- Credit time only when two nearby, fresh reports agree on the station state.
       CASE WHEN ends_at - starts_at <= interval '3 minutes'
                 AND last_reported BETWEEN starts_at - interval '3 minutes' AND starts_at
                 AND next_reported BETWEEN ends_at - interval '3 minutes' AND ends_at
                 AND next_state = state
            THEN state END AS observed_state
FROM reports WHERE ends_at IS NOT NULL;

CREATE OR REPLACE VIEW intermediate.station_interval_hours AS
SELECT station_key, hour_utc, observed_state,
       -- Slice intervals on the UTC timeline so elapsed minutes are unaffected by DST.
       extract(epoch FROM least(ends_at, hour_utc + interval '1 hour')
            - greatest(starts_at, hour_utc)) / 60 AS minutes
FROM intermediate.station_intervals
CROSS JOIN LATERAL generate_series(
    date_trunc('hour', starts_at, 'UTC'), ends_at, interval '1 hour'
) AS bucket(hour_utc)
WHERE hour_utc < ends_at;

CREATE OR REPLACE VIEW gold.lost_trips AS
WITH hourly AS (
    SELECT station_key, hour_utc,
           sum(minutes) AS monitoring_minutes,
           coalesce(sum(minutes) FILTER (WHERE observed_state IS NOT NULL), 0) AS observed_minutes,
           coalesce(sum(minutes) FILTER (WHERE observed_state IN ('Empty', 'Empty and full')), 0)
               AS empty_minutes
    FROM intermediate.station_interval_hours
    GROUP BY 1, 2
)
SELECT hourly.station_key, hour_utc, monitoring_minutes, hourly.observed_minutes, empty_minutes,
       CASE WHEN demand.departures_per_hour IS NOT NULL THEN empty_minutes ELSE 0 END
           AS profiled_empty_minutes,
       -- Preserve null for unobserved hours or empty intervals with no demand profile.
       CASE WHEN hourly.observed_minutes > 0 AND empty_minutes = 0 THEN 0
            WHEN empty_minutes > 0 THEN demand.departures_per_hour * empty_minutes / 60
       END AS estimated_lost_trips
FROM hourly
JOIN gold.live_board board ON board.station_id = hourly.station_key
LEFT JOIN gold.demand_patterns demand ON demand.station_key = hourly.station_key
    AND demand.weekday = extract(isodow FROM hour_utc AT TIME ZONE 'America/New_York')
    AND demand.hour = extract(hour FROM hour_utc AT TIME ZONE 'America/New_York');


CREATE OR REPLACE VIEW gold.platform_health AS
SELECT endpoint, count(*) AS processed_snapshots, max(acquired_at) AS last_acquired_at,
       sum(accepted) AS accepted_rows, sum(rejected) AS rejected_rows,
       percentile_cont(0.95) WITHIN GROUP (
           ORDER BY extract(epoch FROM silver_published_at - acquired_at)
       ) FILTER (WHERE acquired_at >= now() - interval '24 hours')
           AS processing_p95_seconds_24h
FROM bronze.gbfs_load GROUP BY endpoint;

CREATE OR REPLACE VIEW gold.gbfs_hourly_activity AS
SELECT date_trunc('hour', acquired_at, 'UTC') AS hour_utc, endpoint,
       count(*)::bigint AS processed_snapshots,
       sum(accepted)::bigint AS accepted_rows, sum(rejected)::bigint AS rejected_rows
FROM bronze.gbfs_load
WHERE acquired_at >= now() - interval '24 hours'
GROUP BY 1, 2;

CREATE OR REPLACE VIEW gold.trip_archive_quality AS
SELECT bucket, object_name, generation, loaded_at, rows_read, rows_inserted, rows_rejected,
       rows_read - rows_inserted - rows_rejected AS duplicate_ride_ids,
       rows_rejected::numeric / nullif(rows_read, 0) AS rejection_rate
FROM bronze.trip_archive;

CREATE OR REPLACE VIEW gold.historical_publication_health AS
SELECT loaded_at, rows_read, rows_published, rows_rejected, duplicate_ride_ids,
       out_of_period, elapsed_seconds,
       rows_rejected::numeric / nullif(rows_read, 0) AS rejection_rate
FROM silver.historical_batch;

CREATE OR REPLACE VIEW gold.today_inventory_activity AS
WITH observations AS (
    SELECT s.station_id, s.acquired_at, s.bikes, s.last_reported, s.installed AND s.renting AS open,
           lag(s.acquired_at) OVER w AS previous_at,
           lag(s.last_reported) OVER w AS previous_reported,
           lag(s.bikes) OVER w AS previous_bikes,
           lag(s.installed AND s.renting) OVER w AS previous_open
    FROM silver.station_status s
    JOIN silver.station station USING (station_id)
    JOIN silver.region region USING (region_id)
    WHERE region.name IN ('NYC District', 'Bronx')
      AND s.acquired_at >= date_trunc('day', now(), 'America/New_York')
    WINDOW w AS (PARTITION BY s.station_id ORDER BY s.acquired_at)
)
SELECT count(DISTINCT station_id) AS observed_stations, count(*) AS comparable_intervals,
       sum(greatest(previous_bikes - bikes, 0)) AS net_bike_decreases
FROM observations
WHERE open AND previous_open
  AND acquired_at - previous_at <= interval '3 minutes'
  AND last_reported BETWEEN acquired_at - interval '3 minutes' AND acquired_at
  AND previous_reported BETWEEN previous_at - interval '3 minutes' AND previous_at
  AND previous_reported < last_reported;

CREATE OR REPLACE VIEW gold.seasonal_usage_reference AS
WITH today AS (
    SELECT now() AT TIME ZONE 'America/New_York' AS local_now
), daily AS (
    SELECT hour_local::date AS day, sum(departures) AS departures
    FROM intermediate.historical_hour CROSS JOIN today
    WHERE hour_local::date < local_now::date
      AND extract(month FROM hour_local) = extract(month FROM local_now)
      AND extract(isodow FROM hour_local) = extract(isodow FROM local_now)
      AND extract(hour FROM hour_local) < extract(hour FROM local_now)
    GROUP BY hour_local::date, local_now
    HAVING count(DISTINCT hour_local) = extract(hour FROM local_now)
)
SELECT count(*) AS comparable_days, avg(departures) AS expected_departures
FROM daily;

CREATE OR REPLACE VIEW gold.rebalancing AS
WITH forecast AS (
    SELECT station.station_id, station.name, station.lat, station.lon, status.bikes, status.docks,
           status.bikes + demand.arrivals_per_hour - demand.departures_per_hour AS projected_bikes
    FROM silver.station station
    JOIN silver.region region USING (region_id)
    JOIN LATERAL (
        SELECT bikes, docks, last_reported, installed, renting, accepts_returns
        FROM silver.station_status
        WHERE station_id = station.station_id AND acquired_at >= now() - interval '3 minutes'
        ORDER BY acquired_at DESC LIMIT 1
    ) status ON true
    JOIN gold.demand_patterns demand ON demand.station_key = station.station_id
       AND demand.hour = extract(hour FROM now() AT TIME ZONE 'America/New_York')
       AND demand.weekday = extract(isodow FROM now() AT TIME ZONE 'America/New_York')
    WHERE region.name IN ('NYC District', 'Bronx')
      AND status.last_reported >= now() - interval '3 minutes'
      AND status.installed AND status.renting AND status.accepts_returns
),
pairs AS (
    SELECT donor.station_id AS donor_id, donor.name AS donor,
           receiver.station_id AS receiver_id, receiver.name AS receiver,
           least(donor.bikes - 2, floor(donor.projected_bikes - 2),
                 receiver.docks, ceil(2 - receiver.projected_bikes))::integer AS bikes_to_move,
           power(donor.lat - receiver.lat, 2)
               + power((donor.lon - receiver.lon) * cos(radians(receiver.lat)), 2) AS distance_squared
    FROM forecast donor CROSS JOIN forecast receiver
    WHERE donor.station_id <> receiver.station_id AND donor.bikes > 2
      AND donor.projected_bikes >= 3 AND receiver.projected_bikes < 2 AND receiver.docks > 0
      AND abs(donor.lat - receiver.lat) <= 0.03 AND abs(donor.lon - receiver.lon) <= 0.04
),
ranked AS (
    -- Mutual first choices prevent assigning a station to several transfers in this pass.
    SELECT *, row_number() OVER (PARTITION BY donor_id ORDER BY distance_squared, receiver_id) AS donor_rank,
              row_number() OVER (PARTITION BY receiver_id ORDER BY distance_squared, donor_id) AS receiver_rank
    FROM pairs WHERE bikes_to_move > 0
)
SELECT donor_id, donor, receiver_id, receiver, bikes_to_move,
       111.2 * sqrt(distance_squared) AS approximate_km
FROM ranked WHERE donor_rank = 1 AND receiver_rank = 1;
