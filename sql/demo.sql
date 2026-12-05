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
ON CONFLICT DO NOTHING;

WITH seeded AS (
    SELECT ride, date_trunc('hour', now() AT TIME ZONE 'America/New_York')
                    - interval '7 days' + make_interval(mins => ride) AS started
    FROM generate_series(1, 12) AS ride
)
INSERT INTO silver.trip
SELECT 'demo-ride-' || ride, CASE WHEN ride % 2 = 0 THEN 'electric_bike' ELSE 'classic_bike' END,
       started, started + interval '12 minutes', 'DEMO.01', 'DEMO.02', 'member'
FROM seeded ON CONFLICT DO NOTHING;

INSERT INTO silver.weather_hour
SELECT 'historical', (date_trunc('hour', now() AT TIME ZONE 'America/New_York')
                      - interval '7 days' + interval '1 hour') AT TIME ZONE 'America/New_York',
       15, 1, 1, 0, 8, 61, now(), 'demo'
ON CONFLICT DO NOTHING;

COMMIT;
