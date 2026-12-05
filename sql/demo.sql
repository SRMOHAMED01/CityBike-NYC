BEGIN;

INSERT INTO silver.region VALUES ('demo-nyc', 'NYC District', now())
ON CONFLICT DO NOTHING;

INSERT INTO silver.station VALUES
    ('demo-a', 'Demo station A', 'DEMO.01', 'demo-nyc', 40.715, -74.005, 20, now()),
    ('demo-b', 'Demo station B', 'DEMO.02', 'demo-nyc', 40.722, -74.001, 20, now())
ON CONFLICT DO NOTHING;

INSERT INTO silver.station_status
    (station_id, acquired_at, last_reported, bikes, docks, ebikes, installed, renting, accepts_returns)
SELECT station_id, report_at, report_at, bikes, docks, ebikes, true, true, true
FROM (VALUES ('demo-a', 0, 20, 0), ('demo-b', 20, 0, 8)) AS inventory(station_id, bikes, docks, ebikes)
CROSS JOIN generate_series(date_trunc('minute', now()) - interval '10 min',
                           date_trunc('minute', now()), interval '1 min') AS report_at
ON CONFLICT (station_id, acquired_at) DO UPDATE SET bikes = excluded.bikes;

UPDATE silver.station_status
SET bikes = 18
WHERE station_id = 'demo-b'
    AND acquired_at = date_trunc('minute', now());

INSERT INTO bronze.gbfs_load
    (archive, endpoint, acquired_at, accepted, rejected, feed_updated_at, feed_ttl_seconds,
     bronze_written_at, silver_published_at)
VALUES
    ('synthetic/system_regions.json', 'system_regions', now() - interval '15 seconds', 7, 0,
     now() - interval '16 seconds', 60, now() - interval '14.5 seconds', now() - interval '13 seconds'),
    ('synthetic/station_information.json', 'station_information', now() - interval '15 seconds', 2, 0,
     now() - interval '16 seconds', 60, now() - interval '14.5 seconds', now() - interval '13 seconds'),
    ('synthetic/station_status.json', 'station_status', now() - interval '15 seconds', 2, 0,
     now() - interval '16 seconds', 60, now() - interval '14.5 seconds', now() - interval '13 seconds')
ON CONFLICT (archive) DO UPDATE SET
    acquired_at = excluded.acquired_at, accepted = excluded.accepted, rejected = excluded.rejected,
    feed_updated_at = excluded.feed_updated_at, feed_ttl_seconds = excluded.feed_ttl_seconds,
    bronze_written_at = excluded.bronze_written_at,
    silver_published_at = excluded.silver_published_at;

DELETE FROM silver.trip WHERE ride_id LIKE 'demo-ride-%';

WITH seeded AS (
    SELECT ride, date_trunc('hour', now() AT TIME ZONE 'America/New_York')
                    - interval '7 days' + make_interval(mins => ride) AS started
    FROM generate_series(1, 12) AS ride
)
INSERT INTO silver.trip
SELECT 'demo-ride-' || ride, CASE WHEN ride % 2 = 0 THEN 'electric_bike' ELSE 'classic_bike' END,
       started, started + interval '12 minutes', 'DEMO.01', 'DEMO.02', 'member'
FROM seeded ON CONFLICT DO NOTHING;

DELETE FROM silver.trip WHERE ride_id LIKE 'demo-prior-ride-%';

WITH prior_month AS (
    SELECT ride, date_trunc('month', (now() - interval '7 days') AT TIME ZONE 'America/New_York')
                    - interval '1 month' + interval '15 days' + make_interval(mins => ride) AS started
    FROM generate_series(1, 10) AS ride
)
INSERT INTO silver.trip
SELECT 'demo-prior-ride-' || ride,
       CASE WHEN ride <= 4 THEN 'electric_bike' ELSE 'classic_bike' END,
       started, started + interval '12 minutes', 'DEMO.01', 'DEMO.02', 'member'
FROM prior_month ON CONFLICT DO NOTHING;

INSERT INTO bronze.trip_archive
    (bucket, object_name, generation, loaded_at, rows_read, rows_inserted, rows_rejected)
VALUES ('synthetic-fixture', 'sql/demo.sql', 1, now(), 22, 22, 0)
ON CONFLICT (bucket, object_name, generation) DO UPDATE SET
    loaded_at = excluded.loaded_at, rows_read = excluded.rows_read,
    rows_inserted = excluded.rows_inserted, rows_rejected = excluded.rows_rejected;

INSERT INTO silver.weather_hour
SELECT 'historical', (date_trunc('hour', now() AT TIME ZONE 'America/New_York')
                      - interval '7 days' + interval '1 hour') AT TIME ZONE 'America/New_York',
       15, 1, 1, 0, 8, 61, now(), 'demo'
ON CONFLICT DO NOTHING;

COMMIT;
