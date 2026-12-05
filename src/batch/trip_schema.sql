CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE IF NOT EXISTS bronze.trip_archive (
    bucket text NOT NULL,
    object_name text NOT NULL,
    generation bigint NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now(),
    rows_read bigint NOT NULL,
    rows_inserted bigint NOT NULL,
    rows_rejected bigint NOT NULL,
    PRIMARY KEY (bucket, object_name, generation),
    CHECK (rows_inserted + rows_rejected <= rows_read)
);

CREATE TABLE IF NOT EXISTS silver.trip (
    ride_id text PRIMARY KEY,
    rideable_type text NOT NULL,
    started_at_local timestamp NOT NULL,
    ended_at_local timestamp NOT NULL,
    start_station_id text,
    end_station_id text,
    member_casual text NOT NULL,
    CHECK (ended_at_local >= started_at_local)
);

CREATE INDEX IF NOT EXISTS trip_departure_idx
    ON silver.trip (start_station_id, started_at_local);

CREATE TABLE IF NOT EXISTS bronze.trip_reject (
    bucket text NOT NULL,
    object_name text NOT NULL,
    generation bigint NOT NULL,
    csv_part text NOT NULL,
    line_number bigint NOT NULL,
    ride_id text,
    reason text NOT NULL,
    PRIMARY KEY (bucket, object_name, generation, csv_part, line_number),
    FOREIGN KEY (bucket, object_name, generation)
        REFERENCES bronze.trip_archive DEFERRABLE INITIALLY DEFERRED
);
CREATE TABLE IF NOT EXISTS silver.historical_batch (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    loaded_at timestamptz NOT NULL DEFAULT now(),
    rows_published bigint NOT NULL CHECK (rows_published > 0)
);
ALTER TABLE silver.historical_batch
    ADD COLUMN IF NOT EXISTS rows_read bigint,
    ADD COLUMN IF NOT EXISTS rows_rejected bigint,
    ADD COLUMN IF NOT EXISTS duplicate_ride_ids bigint,
    ADD COLUMN IF NOT EXISTS out_of_period bigint,
    ADD COLUMN IF NOT EXISTS elapsed_seconds double precision;
CREATE TABLE IF NOT EXISTS silver.historical_hour (
    source_id text,
    hour_local timestamp NOT NULL,
    departures bigint NOT NULL CHECK (departures >= 0),
    arrivals bigint NOT NULL CHECK (arrivals >= 0),
    UNIQUE NULLS NOT DISTINCT (source_id, hour_local)
);
CREATE TABLE IF NOT EXISTS silver.historical_route (
    origin_id text NOT NULL,
    destination_id text NOT NULL,
    trips bigint NOT NULL CHECK (trips > 0),
    PRIMARY KEY (origin_id, destination_id)
);
CREATE TABLE IF NOT EXISTS silver.historical_month (
    month date PRIMARY KEY,
    trips bigint NOT NULL CHECK (trips > 0),
    electric_trips bigint NOT NULL CHECK (electric_trips >= 0),
    classic_trips bigint NOT NULL CHECK (classic_trips >= 0),
    member_trips bigint NOT NULL CHECK (member_trips >= 0),
    casual_trips bigint NOT NULL CHECK (casual_trips >= 0)
);
