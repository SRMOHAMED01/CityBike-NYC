CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE IF NOT EXISTS bronze.gbfs_load (
    archive text PRIMARY KEY,
    endpoint text NOT NULL,
    acquired_at timestamptz NOT NULL,
    accepted integer NOT NULL,
    rejected integer NOT NULL
);

ALTER TABLE bronze.gbfs_load
    ADD COLUMN IF NOT EXISTS feed_updated_at timestamptz,
    ADD COLUMN IF NOT EXISTS feed_ttl_seconds integer,
    ADD COLUMN IF NOT EXISTS bronze_written_at timestamptz,
    ADD COLUMN IF NOT EXISTS silver_published_at timestamptz;

CREATE TABLE IF NOT EXISTS bronze.gbfs_reject (
    archive text REFERENCES bronze.gbfs_load,
    ordinal integer,
    reason text NOT NULL,
    PRIMARY KEY (archive, ordinal)
);

CREATE TABLE IF NOT EXISTS silver.region (
    region_id text PRIMARY KEY,
    name text NOT NULL,
    acquired_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS silver.station (
    station_id text PRIMARY KEY,
    name text NOT NULL,
    short_name text,
    region_id text,
    lat double precision NOT NULL,
    lon double precision NOT NULL,
    capacity integer,
    acquired_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS silver.station_status (
    station_id text NOT NULL,
    acquired_at timestamptz NOT NULL,
    last_reported timestamptz,
    bikes integer NOT NULL,
    docks integer NOT NULL,
    ebikes integer,
    bikes_disabled integer,
    docks_disabled integer,
    installed boolean NOT NULL,
    renting boolean NOT NULL,
    accepts_returns boolean NOT NULL,
    state text GENERATED ALWAYS AS (
        CASE WHEN NOT installed OR NOT (renting OR accepts_returns) THEN 'Unavailable'
             WHEN renting AND accepts_returns AND bikes = 0 AND docks = 0 THEN 'Empty and full'
             WHEN renting AND bikes = 0 THEN 'Empty'
             WHEN accepts_returns AND docks = 0 THEN 'Full'
             ELSE 'Available' END
    ) STORED,
    PRIMARY KEY (station_id, acquired_at)
);

CREATE OR REPLACE VIEW gold.live_board AS
WITH observations AS (
    -- A feed can be current even when an individual station's report is stale.
    SELECT status.*,
           CASE WHEN last_reported BETWEEN acquired_at - interval '3 minutes' AND acquired_at
                THEN state END AS observed_state
    FROM silver.station_status AS status
),
newest AS (
    SELECT DISTINCT ON (station_id) *
    FROM observations ORDER BY station_id, acquired_at DESC
),
changes AS (
    SELECT status.station_id, status.acquired_at,
           lag(status.acquired_at) OVER w AS previous_time,
           lag(status.observed_state) OVER w AS previous_state,
           status.observed_state
    FROM observations AS status
    JOIN newest ON newest.station_id = status.station_id
    WHERE newest.observed_state IN ('Empty', 'Full', 'Empty and full')
    WINDOW w AS (PARTITION BY status.station_id ORDER BY status.acquired_at)
),
starts AS (
    -- A state change, stale report or polling gap breaks the observed run.
    SELECT station_id, max(acquired_at) AS since
    FROM changes
    WHERE observed_state IS NOT NULL
      AND (previous_state IS DISTINCT FROM observed_state
           OR acquired_at - previous_time > interval '3 minutes')
    GROUP BY station_id
)
SELECT station.station_id, station.name, station.lat, station.lon, region.name AS region,
       coalesce(newest.state, 'No data') AS state, newest.bikes, newest.docks,
       newest.ebikes, newest.acquired_at, newest.last_reported,
       CASE WHEN newest.last_reported >= now() - interval '3 minutes'
                  AND newest.acquired_at >= now() - interval '3 minutes'
            THEN false ELSE true END AS stale,
       floor(extract(epoch FROM newest.acquired_at - starts.since) / 60)::integer
           AS observed_minutes
FROM silver.station AS station
JOIN silver.region AS region USING (region_id)
LEFT JOIN newest USING (station_id)
LEFT JOIN starts USING (station_id)
WHERE region.name IN ('NYC District', 'Bronx');
