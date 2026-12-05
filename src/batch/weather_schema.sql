CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE IF NOT EXISTS silver.weather_hour (
    source text,
    hour_utc timestamptz,
    temperature_c double precision,
    precipitation_mm double precision,
    rain_mm double precision,
    snowfall_cm double precision,
    wind_kph double precision,
    weather_code integer,
    acquired_at timestamptz NOT NULL,
    archive text NOT NULL,
    PRIMARY KEY (source, hour_utc)
);
