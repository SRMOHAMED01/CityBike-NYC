"""Archive GBFS responses and publish validated observations."""

import argparse
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import random
import signal
from threading import Event, Thread
import time
from urllib.parse import urlsplit
from urllib.request import urlopen

import psycopg
from psycopg import sql
from pydantic import BaseModel, Field, ValidationError, model_validator


LOG = logging.getLogger("gbfs")
INDEX = "https://gbfs.citibikenyc.com/gbfs/gbfs.json"
ROOT = Path(os.getenv("BRONZE_DIR", "/data/gbfs"))
HTTP_TIMEOUT = float(os.getenv("GBFS_HTTP_TIMEOUT", "15"))


class Region(BaseModel):
    region_id: str
    name: str


class Station(BaseModel):
    station_id: str
    name: str
    short_name: str | None = None
    region_id: str | None = None
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    capacity: int | None = Field(default=None, ge=0)


class Status(BaseModel):
    station_id: str
    last_reported: datetime | None = None
    num_bikes_available: int = Field(ge=0)
    num_docks_available: int = Field(ge=0)
    num_ebikes_available: int | None = Field(default=None, ge=0)
    num_bikes_disabled: int | None = Field(default=None, ge=0)
    num_docks_disabled: int | None = Field(default=None, ge=0)
    is_installed: bool
    is_renting: bool
    is_returning: bool

    @model_validator(mode="after")
    def validate_inventory(self):
        if self.num_ebikes_available is not None and self.num_ebikes_available > self.num_bikes_available:
            raise ValueError("Available e-bikes exceed available bikes")
        return self


MODELS = {
    "system_regions": (Region, "regions", "region", ("region_id",)),
    "station_information": (Station, "stations", "station", ("station_id",)),
    "station_status": (Status, "stations", "station_status", ("station_id", "acquired_at")),
}
STATUS_COLUMNS = (
    "station_id", "last_reported", "bikes", "docks", "ebikes",
    "bikes_disabled", "docks_disabled", "installed", "renting", "accepts_returns",
)


def archive(endpoint, url):
    if urlsplit(url).scheme != "https":
        raise ValueError("GBFS endpoints must use HTTPS")
    # The discovered URL and response URL must both use HTTPS.
    with urlopen(url, timeout=HTTP_TIMEOUT) as response:  # nosec B310
        if urlsplit(response.geturl()).scheme != "https":
            raise ValueError("GBFS response must use HTTPS")
        data = response.read()
    acquired = datetime.now(timezone.utc)
    partition = ROOT / endpoint
    partition.mkdir(parents=True, exist_ok=True)
    path = partition / (acquired.strftime("%Y%m%dT%H%M%S.%fZ") + ".json")
    # Replay only sees .json files after the complete response is flushed and renamed.
    pending = path.with_suffix(".tmp")
    with pending.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)
    return path, data


def publish(db, path, payload):
    endpoint = path.parent.name
    acquired = datetime.strptime(path.stem, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc)
    identity = path.relative_to(ROOT).as_posix()
    model, source_key, table, conflict = MODELS[endpoint]
    columns = (*model.model_fields, "acquired_at")
    if model is Status:
        columns = (*STATUS_COLUMNS, "acquired_at")
    action = sql.SQL("DO NOTHING")
    if model is not Status:
        # An archive replay can deliver metadata older than the current station record.
        assignments = sql.SQL(", ").join(
            sql.SQL("{0} = excluded.{0}").format(sql.Identifier(key))
            for key in columns if key not in conflict
        )
        action = sql.SQL(
            "DO UPDATE SET {} WHERE excluded.acquired_at >= target.acquired_at"
        ).format(assignments)
    statement = sql.SQL(
        "INSERT INTO {} AS target ({}) VALUES ({}) ON CONFLICT ({}) {}"
    ).format(
        sql.Identifier("silver", table), sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(sql.Placeholder() for _ in columns),
        sql.SQL(", ").join(map(sql.Identifier, conflict)), action,
    )
    feed_updated_at = None
    feed_ttl = None
    if isinstance(payload, dict):
        source_updated_at = payload.get("last_updated")
        if type(source_updated_at) in (int, float):
            try:
                feed_updated_at = datetime.fromtimestamp(source_updated_at, timezone.utc)
            except (OverflowError, OSError, ValueError):
                pass
        source_ttl = payload.get("ttl")
        if type(source_ttl) is int and 0 <= source_ttl < 2**31:
            feed_ttl = source_ttl
    written_at = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)

    # Roll back the archive claim if any write fails so replay can try the same snapshot again.
    with db.transaction():
        claimed = db.execute(
            """INSERT INTO bronze.gbfs_load
                   (archive, endpoint, acquired_at, accepted, rejected, feed_updated_at,
                    feed_ttl_seconds, bronze_written_at)
               VALUES (%s, %s, %s, 0, 0, %s, %s, %s)
               ON CONFLICT DO NOTHING RETURNING archive""",
            (identity, endpoint, acquired, feed_updated_at, feed_ttl, written_at),
        ).fetchone()
        if not claimed:
            return
        valid, rejected = [], []
        try:
            records = payload["data"][source_key]
            if not isinstance(records, list):
                raise TypeError("expected a list")
        except (KeyError, TypeError) as error:
            records = []
            rejected.append((identity, 0, f"invalid feed envelope: {error}"))
        for ordinal, record in enumerate(records, 1):
            try:
                parsed = model.model_validate(record)
                if isinstance(parsed, Status) and parsed.last_reported is not None:
                    # An epoch-era sentinel means the station's reporting time is unknown.
                    if parsed.last_reported.year < 2000:
                        parsed.last_reported = None
                    elif parsed.last_reported.tzinfo is None or parsed.last_reported > acquired:
                        raise ValueError("Invalid station reporting time")
                if not getattr(parsed, next(iter(model.model_fields))):
                    raise ValueError("Missing identifier")
                valid.append((*parsed.model_dump().values(), acquired))
            except (ValidationError, ValueError) as error:
                rejected.append((identity, ordinal, str(error)[:600]))
        with db.cursor() as cursor:
            cursor.executemany(statement, valid)
            cursor.executemany("INSERT INTO bronze.gbfs_reject VALUES (%s, %s, %s)", rejected)
        db.execute(
            """UPDATE bronze.gbfs_load SET accepted=%s, rejected=%s,
               silver_published_at=clock_timestamp() WHERE archive=%s""",
            (len(valid), len(rejected), identity),
        )
    LOG.info("%s: %d accepted, %d rejected", endpoint, len(valid), len(rejected))


def decode(data):
    try:
        return json.loads(data)
    except (UnicodeError, ValueError):
        return None


def replay(db):
    processed = {row[0] for row in db.execute("SELECT archive FROM bronze.gbfs_load")}
    for endpoint in MODELS:
        for path in sorted((ROOT / endpoint).glob("*.json")):
            if path.relative_to(ROOT).as_posix() not in processed:
                publish(db, path, decode(path.read_bytes()))


def publish_pending(stop: Event, wake: Event) -> None:
    db = None
    delay = 2
    try:
        while not stop.is_set():
            wake.wait(30)
            wake.clear()
            if stop.is_set():
                break
            try:
                if db is None:
                    db = psycopg.connect(
                        os.environ["DATABASE_URL"], autocommit=True, connect_timeout=5
                    )
                replay(db)
                delay = 2
            except (psycopg.Error, OSError):
                LOG.exception("Publication failed; snapshots remain available for replay")
                if db is not None:
                    db.close()
                    db = None
                stop.wait(delay + random.random())
                delay = min(delay * 2, 30)
                wake.set()
    finally:
        if db is not None:
            db.close()


def acquire(stop: Event, wake: Event) -> None:
    while not stop.is_set():
        try:
            _, raw = archive("discovery", INDEX)
            feeds = {feed["name"]: feed["url"] for feed in json.loads(raw)["data"]["en"]["feeds"]}
            if not MODELS.keys() <= feeds.keys():
                raise ValueError("GBFS discovery did not include the required feeds")
            break
        except (OSError, ValueError, KeyError, TypeError) as error:
            LOG.warning("GBFS discovery failed: %s", error)
            stop.wait(30 + random.random())
    else:
        return

    due = dict.fromkeys(MODELS, 0.0)
    while not stop.is_set():
        for endpoint, scheduled in due.items():
            if stop.is_set():
                return
            if time.monotonic() < scheduled:
                continue
            try:
                _, raw = archive(endpoint, feeds[endpoint])
                wake.set()
                payload = decode(raw)
                ttl = float(payload.get("ttl", 60)) if isinstance(payload, dict) else 60
                due[endpoint] = time.monotonic() + max(ttl, 15)
            except (OSError, ValueError, TypeError) as error:
                LOG.warning("Could not poll %s: %s", endpoint, error)
                due[endpoint] = time.monotonic() + 60 + random.random() * 5
        stop.wait(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.replay:
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
            replay(db)
    else:
        if "DATABASE_URL" not in os.environ:
            parser.error("set DATABASE_URL for snapshot publication")
        stop, wake = Event(), Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        # PostgreSQL backoff and backlog processing must not interrupt raw capture.
        worker = Thread(target=publish_pending, args=(stop, wake), daemon=True)
        wake.set()
        worker.start()
        try:
            acquire(stop, wake)
        finally:
            stop.set()
            wake.set()
            worker.join(timeout=8)


if __name__ == "__main__":
    main()
