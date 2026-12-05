"""Load a Citi Bike ZIP into PostgreSQL with an atomic per-object manifest."""

import argparse
import csv
from datetime import datetime
from hashlib import sha256
from io import TextIOWrapper
import os
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile, TemporaryFile
from zipfile import ZipFile

import psycopg
from psycopg import sql
from google.cloud import storage


FIELDS = ("ride_id", "rideable_type", "started_at", "ended_at",
          "start_station_id", "end_station_id", "member_casual")
COLUMNS = sql.SQL(", ").join(map(sql.Identifier, (
    "ride_id", "rideable_type", "started_at_local", "ended_at_local",
    "start_station_id", "end_station_id", "member_casual",
)))
MANIFEST = """
    SELECT rows_read, rows_inserted, rows_rejected FROM bronze.trip_archive
    WHERE bucket = %s AND object_name = %s AND generation = %s
"""


def trip_values(row):
    values = [(row.get(field) or "").strip() for field in FIELDS]
    ride_id, kind, start, end, origin, destination, member = values
    if None in row or any("\x00" in value for value in values):
        raise ValueError("invalid CSV record")
    started, ended = datetime.fromisoformat(start), datetime.fromisoformat(end)
    if started.tzinfo is not None or ended.tzinfo is not None or ended < started:
        raise ValueError("invalid local timestamps")
    if not ride_id or not kind or member not in {"member", "casual"}:
        raise ValueError("invalid ride identifiers")
    return ride_id, kind, started, ended, origin or None, destination or None, member


def load_archive(db, path, identity):
    with db.transaction():
        # Serialize retries for the same object generation before checking its manifest.
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                   (f"{identity[0]}/{identity[1]}#{identity[2]}",))
        if db.execute(MANIFEST, identity).fetchone():
            print("Archive already loaded.", flush=True)
            return

        db.execute(sql.SQL("CREATE TEMP TABLE staged ON COMMIT DROP AS "
                           "SELECT {columns} FROM silver.trip WITH NO DATA").format(columns=COLUMNS))
        total = rejected = 0
        with ZipFile(path) as archive, TemporaryFile(
            mode="w+t", encoding="utf-8", newline=""
        ) as rejects:
            reject_rows = csv.writer(rejects)
            parts = sorted(
                item.filename for item in archive.infolist()
                if not item.is_dir() and item.filename.lower().endswith(".csv")
                and "__MACOSX" not in PurePosixPath(item.filename).parts
                and not PurePosixPath(item.filename).name.startswith(".")
            )
            if not parts:
                raise ValueError("archive contains no trip CSV")
            with db.cursor().copy(sql.SQL("COPY staged ({}) FROM STDIN").format(COLUMNS)) as copy:
                for part in parts:
                    with TextIOWrapper(archive.open(part), encoding="utf-8-sig", newline="") as stream:
                        rows = csv.DictReader(stream)
                        if not set(FIELDS).issubset(rows.fieldnames or []):
                            raise ValueError(f"unexpected headers in {part}")
                        for row in rows:
                            total += 1
                            try:
                                values = trip_values(row)
                            except ValueError as error:
                                rejected += 1
                                reject_rows.writerow((
                                    part, rows.line_num,
                                    (row.get("ride_id") or "").replace("\x00", ""),
                                    str(error),
                                ))
                                continue
                            copy.write_row(values)
            # Finish the valid-row COPY before writing rejects on the same connection.
            rejects.seek(0)
            with db.cursor().copy("COPY bronze.trip_reject FROM STDIN") as copy:
                for part, line, ride_id, reason in csv.reader(rejects):
                    copy.write_row((*identity, part, int(line), ride_id or None, reason))

        added = db.execute(sql.SQL("""
            INSERT INTO silver.trip ({columns})
            SELECT {columns} FROM staged
            ORDER BY ride_id, started_at_local, ended_at_local, rideable_type,
                     start_station_id, end_station_id, member_casual
            ON CONFLICT (ride_id) DO NOTHING
        """).format(columns=COLUMNS)).rowcount
        db.execute("""
            INSERT INTO bronze.trip_archive
                (bucket, object_name, generation, rows_read, rows_inserted, rows_rejected)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (*identity, total, added, rejected))
    print(f"Read: {total}, inserted: {added}, rejected: {rejected}, "
          f"duplicate ride IDs: {total - added - rejected}", flush=True)


def archive_blob(blob: storage.Blob, root: Path) -> Path:
    """Preserve the exact generation before opening a database transaction."""
    identity = f"{blob.bucket.name}/{blob.name}#{blob.generation}"
    # Hash the full object identity so slashes in object names cannot change the archive path.
    directory = root / sha256(identity.encode()).hexdigest()
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / "source.zip"
    with NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as stream:
        pending = Path(stream.name)
    try:
        blob.download_to_filename(pending, if_generation_match=int(blob.generation), checksum="auto")
        if pending.stat().st_size != blob.size:
            raise ValueError(f"Incomplete download for {blob.name}")
        pending.replace(destination)
    finally:
        pending.unlink(missing_ok=True)
    return destination


def main():
    parser = argparse.ArgumentParser()
    action = parser.add_subparsers(required=True, dest="action")
    listing = action.add_parser("list")
    listing.add_argument("bucket", nargs="?")
    listing.add_argument("--prefix")
    loading = action.add_parser("load")
    loading.add_argument("bucket")
    loading.add_argument("object")
    args = parser.parse_args()

    client = storage.Client()
    if args.action == "list":
        if args.bucket:
            for item in client.list_blobs(args.bucket, prefix=args.prefix):
                if item.name.lower().endswith(".zip"):
                    print(item.name, item.size)
        else:
            for bucket in client.list_buckets():
                print(bucket.name)
        return

    blob = client.bucket(args.bucket).get_blob(args.object)
    if blob is None:
        raise SystemExit("ZIP object not found.")
    identity = (args.bucket, blob.name, int(blob.generation))
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        db.execute(Path(__file__).with_name("trip_schema.sql").read_text(encoding="utf-8"))
        if db.execute(MANIFEST, identity).fetchone():
            print("Archive already loaded.", flush=True)
            return
        root = Path(os.environ.get("TRIP_BRONZE_DIR", "/data/trips"))
        archive = archive_blob(blob, root)
        print(f"Retained Bronze ZIP: {archive}", flush=True)
        load_archive(db, archive, identity)


if __name__ == "__main__":
    main()
