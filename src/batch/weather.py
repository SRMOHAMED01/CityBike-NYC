"""Archive and load hourly Open-Meteo weather for a NYC reference point."""

import argparse
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import psycopg


FIELDS = ("temperature_2m", "precipitation", "rain", "snowfall", "wind_speed_10m", "weather_code")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    args = parser.parse_args()
    if bool(args.start) != bool(args.end) or (args.start and args.start > args.end):
        parser.error("provide an ordered pair of historical dates, or omit both for forecast")
    archive = bool(args.start)
    source = "historical" if archive else "forecast"
    base = "https://archive-api.open-meteo.com/v1/archive" if archive else "https://api.open-meteo.com/v1/forecast"
    # UTC keeps the weather-hour key unique when New York repeats an hour in autumn.
    query = {"latitude": 40.7128, "longitude": -74.0060, "hourly": ",".join(FIELDS), "timezone": "GMT"}
    if archive:
        query.update(start_date=args.start, end_date=args.end)
    else:
        query["forecast_days"] = 2
    # Both Open-Meteo endpoint URLs are fixed HTTPS constants.
    with urlopen(f"{base}?{urlencode(query)}", timeout=25) as response:  # nosec B310
        raw = response.read()
    acquired = datetime.now(timezone.utc)
    folder = Path(os.environ.get("WEATHER_BRONZE_DIR", "/data/weather")) / source
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (acquired.strftime("%Y%m%dT%H%M%S.%fZ") + ".json")
    pending = path.with_suffix(".tmp")
    with pending.open("wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)

    hourly = json.loads(raw)["hourly"]
    rows = [
        (source, datetime.fromisoformat(ts).replace(tzinfo=timezone.utc), *values, acquired, str(path))
        for ts, *values in zip(hourly["time"], *(hourly[name] for name in FIELDS), strict=True)
    ]
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute(Path(__file__).with_name("weather_schema.sql").read_text(encoding="utf-8"))
        with db.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO silver.weather_hour VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (source, hour_utc) DO UPDATE SET
                       temperature_c=excluded.temperature_c, precipitation_mm=excluded.precipitation_mm,
                       rain_mm=excluded.rain_mm, snowfall_cm=excluded.snowfall_cm,
                       wind_kph=excluded.wind_kph, weather_code=excluded.weather_code,
                       acquired_at=excluded.acquired_at, archive=excluded.archive
                   WHERE excluded.acquired_at >= weather_hour.acquired_at""", rows
            )
    print(f"{source}: {len(rows)} hourly records loaded")


if __name__ == "__main__":
    main()
