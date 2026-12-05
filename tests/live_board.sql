BEGIN;

INSERT INTO silver.region VALUES ('__test_region__', 'NYC District', now());
INSERT INTO silver.station VALUES
    ('__test_station__', 'Fixture', '0000.00', '__test_region__', 40.71, -74, 20, now());
INSERT INTO silver.station_status
    (station_id, acquired_at, last_reported, bikes, docks, installed, renting, accepts_returns)
VALUES
    ('__test_station__', now() - interval '15 minutes', now() - interval '15 minutes', 0, 20, true, true, true),
    ('__test_station__', now() - interval '2 minutes', now() - interval '2 minutes', 0, 20, true, true, true),
    ('__test_station__', now() - interval '1 minute', now() - interval '1 minute', 0, 20, true, true, true);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM gold.live_board
        WHERE station_id = '__test_station__'
          AND state = 'Empty' AND observed_minutes = 1 AND NOT stale
    ) THEN
        RAISE EXCEPTION 'Gap and empty-duration rules failed';
    END IF;
END $$;

UPDATE silver.station_status
SET last_reported = now() - interval '10 minutes'
WHERE station_id = '__test_station__' AND acquired_at = now() - interval '2 minutes';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM gold.live_board
        WHERE station_id = '__test_station__'
          AND state = 'Empty' AND observed_minutes = 0 AND NOT stale
    ) THEN
        RAISE EXCEPTION 'Stale report must break observed duration';
    END IF;
END $$;

INSERT INTO silver.station_status
    (station_id, acquired_at, last_reported, bikes, docks, installed, renting, accepts_returns)
VALUES ('__test_station__', now(), now(), 20, 0, true, true, true);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM gold.live_board
        WHERE station_id = '__test_station__'
          AND state = 'Full' AND observed_minutes = 0 AND NOT stale
    ) THEN
        RAISE EXCEPTION 'Full-state transition failed';
    END IF;
END $$;

ROLLBACK;
