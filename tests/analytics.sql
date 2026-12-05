BEGIN;

INSERT INTO silver.region VALUES ('fixture-nyc', 'NYC District', now());
INSERT INTO silver.station VALUES
    ('fixture-live', 'Fixture Station', '0001.01', 'fixture-nyc', 40.71, -74.00, 20, now()),
    ('fixture-unprofiled', 'No Profile', '0002.02', 'fixture-nyc', 40.72, -74.00, 20, now());

INSERT INTO silver.trip VALUES
    ('unresolved', 'classic_bike', '2026-04-06 10:01', '2026-04-06 10:12', 'missing', 'missing', 'member');

INSERT INTO silver.trip
SELECT 'prior-month-' || ride, 'electric_bike', '2026-03-02 10:01', '2026-03-02 10:12',
       'unmapped', 'unmapped', 'member'
FROM generate_series(1, 100) AS ride;

INSERT INTO silver.trip
SELECT 'at-seven-' || ride, 'classic_bike', '2026-04-06 07:01', '2026-04-06 07:15',
       '0001.01', '0001.01', 'member'
FROM generate_series(1, 12) AS ride;

INSERT INTO silver.trip
SELECT 'at-eight-' || ride, 'electric_bike', '2026-04-06 08:01', '2026-04-06 08:15',
       '0001.01', '0001.01', 'casual'
FROM generate_series(1, 60) AS ride;

INSERT INTO silver.station_status
    (station_id, acquired_at, last_reported, bikes, docks, installed, renting, accepts_returns)
SELECT fixture.station_key, observed, observed, 0, 20, true, true, true
FROM generate_series('2026-04-13 11:40+00'::timestamptz, '2026-04-13 12:30+00', '2 minutes') AS observed
CROSS JOIN (VALUES ('fixture-live'), ('fixture-unprofiled')) AS fixture(station_key);

INSERT INTO silver.station_status
    (station_id, acquired_at, last_reported, bikes, docks, installed, renting, accepts_returns)
SELECT 'fixture-live', observed, observed, bikes, 20, true, true, true
FROM (VALUES (clock_timestamp() - interval '2 minutes', 8),
             (clock_timestamp() - interval '1 minute', 5)) AS snapshot(observed, bikes);

INSERT INTO silver.weather_hour
VALUES ('historical', '2026-04-06 12:00+00', 10, 1, 1, 0, 5, 61, now(), 'fixture'),
       ('historical', '2026-04-06 13:00+00', 10, 0, 0, 0, 5, 0, now(), 'fixture');

INSERT INTO bronze.gbfs_load
    (archive, endpoint, acquired_at, accepted, rejected, feed_updated_at, feed_ttl_seconds,
     bronze_written_at, silver_published_at)
VALUES ('fixture/health.json', 'fixture_station_status', now() - interval '3 seconds',
    2, 1, now() - interval '4 seconds', 60, now() - interval '2 seconds',
    now() - interval '1 second');

DO $$
BEGIN
    IF (SELECT sum(estimated_lost_trips) FROM gold.lost_trips WHERE station_key = 'fixture-live')
        IS DISTINCT FROM 34::numeric THEN
        RAISE EXCEPTION 'The case 07:40 to 08:30 must estimate 34 lost trips';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM gold.lost_trips WHERE station_key = 'fixture-unprofiled'
        GROUP BY station_key
        HAVING sum(empty_minutes) = 50 AND sum(profiled_empty_minutes) = 0
           AND sum(estimated_lost_trips) IS NULL
    ) THEN
        RAISE EXCEPTION 'Missing profiles must preserve unestimated outage minutes';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM gold.demand_patterns
        WHERE station_key = 'fixture-live' AND weekday = 1 AND hour = 9
          AND sample_hours = 1 AND departures_per_hour = 0
    ) THEN
        RAISE EXCEPTION 'Eligible zero-departure hours must enter the profile';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM gold.weather_impact WHERE hour = 7 AND rainy_departures = 12)
       OR NOT EXISTS (SELECT 1 FROM gold.weather_impact WHERE hour = 8 AND dry_departures = 60) THEN
        RAISE EXCEPTION 'Rain totals must align with the preceding business hour';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM gold.monthly_usage WHERE month = '2026-04-01'
          AND trips = 73 AND electric_trips = 60 AND monthly_growth = -0.27
    ) OR NOT EXISTS (
        SELECT 1 FROM gold.busiest_routes WHERE origin_id = '0001.01'
          AND destination_id = '0001.01' AND trips = 72
    ) THEN
        RAISE EXCEPTION 'Monthly and directional counts must reconcile to accepted history';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM gold.today_inventory_activity
        WHERE observed_stations >= 1 AND comparable_intervals >= 1 AND net_bike_decreases >= 3
    ) THEN
        RAISE EXCEPTION 'Current-day inventory activity must use fresh comparable snapshots';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM gold.gbfs_hourly_activity
        WHERE endpoint = 'fixture_station_status' AND processed_snapshots = 1
          AND accepted_rows = 2 AND rejected_rows = 1
    ) THEN
        RAISE EXCEPTION 'The dashboard health timeline must expose committed feed processing';
    END IF;
END $$;

ROLLBACK;
