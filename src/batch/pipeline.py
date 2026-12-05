"""Benchmark and publish a validated, partitioned Spark run from Bronze ZIPs."""

import argparse
import json
import shutil
from datetime import date
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from pyspark.sql import SparkSession, Window, functions as F, types as T


COLUMNS = (
    "ride_id", "rideable_type", "started_at", "ended_at", "start_station_name",
    "start_station_id", "end_station_name", "end_station_id", "start_lat",
    "start_lng", "end_lat", "end_lng", "member_casual",
)
SCHEMA = T.StructType([T.StructField(name, T.StringType()) for name in COLUMNS])


def extract_parts(archives: list[Path], folder: Path) -> list[str]:
    parts = []
    for index, archive_path in enumerate(archives):
        with ZipFile(archive_path) as archive:
            archive_parts = []
            for member in archive.infolist():
                name = PurePosixPath(member.filename)
                if (member.is_dir() or name.suffix.lower() != ".csv"
                        or any(part.startswith(".") or part == "__MACOSX" for part in name.parts)):
                    continue
                # Generate the output path instead of trusting ZIP member names.
                target = folder / f"{index:04d}-{len(archive_parts):04d}.csv"
                with archive.open(member) as source, target.open("wb") as stream:
                    shutil.copyfileobj(source, stream)
                archive_parts.append(str(target))
            if not archive_parts:
                raise ValueError(f"No trip CSV files found in {archive_path}")
            parts.extend(archive_parts)
    return parts


def write_aggregates(rides, output: Path) -> None:
    departures = rides.selectExpr(
        "start_station_id as source_id", "date_trunc('hour', started_at_local) as hour_local",
        "1 as departures", "0 as arrivals",
    )
    arrivals = rides.selectExpr(
        "end_station_id as source_id", "date_trunc('hour', ended_at_local) as hour_local",
        "0 as departures", "1 as arrivals",
    )
    hourly = departures.unionByName(arrivals).groupBy("source_id", "hour_local").agg(
        F.sum("departures").alias("departures"), F.sum("arrivals").alias("arrivals"),
    )
    routes = (
        rides.where("start_station_id is not null and end_station_id is not null")
        .groupBy(F.col("start_station_id").alias("origin_id"),
                 F.col("end_station_id").alias("destination_id"))
        .agg(F.count("*").alias("trips"))
    )
    monthly = rides.groupBy(F.trunc("started_at_local", "month").alias("month")).agg(
        F.count("*").alias("trips"),
        F.count_if(F.col("rideable_type") == "electric_bike").alias("electric_trips"),
        F.count_if(F.col("rideable_type") == "classic_bike").alias("classic_trips"),
        F.count_if(F.col("member_casual") == "member").alias("member_trips"),
        F.count_if(F.col("member_casual") == "casual").alias("casual_trips"),
    )
    for name, aggregate in (("hours", hourly), ("routes", routes), ("months", monthly)):
        aggregate.write.option("header", True).csv(str(output / name))


def process(spark: SparkSession, parts: list[str], output: Path,
            start: date | None = None, end: date | None = None) -> dict[str, int]:
    rides = (
        spark.read.schema(SCHEMA).option("header", True).option("enforceSchema", False)
        .option("mode", "FAILFAST").csv(parts)
        .withColumn("source_part", F.input_file_name())
        .withColumn("started_at_local", F.expr("try_cast(started_at as timestamp_ntz)"))
        .withColumn("ended_at_local", F.expr("try_cast(ended_at as timestamp_ntz)"))
    )
    valid = (
        (F.length(F.trim("ride_id")) > 0)
        & F.col("rideable_type").isin("classic_bike", "electric_bike")
        & F.col("member_casual").isin("member", "casual")
        & (F.col("ended_at_local") >= F.col("started_at_local"))
    )
    rides = rides.withColumn("valid", F.coalesce(valid, F.lit(False))).persist()
    try:
        valid_rides = rides.where("valid")
        accepted = valid_rides.drop("valid")
        if start is not None and end is not None:
            accepted = accepted.where(
                (F.col("started_at_local") >= F.lit(start))
                & (F.col("started_at_local") < F.lit(end))
            )
        # Pick a deterministic winner when the same ride appears in multiple input parts.
        order = Window.partitionBy("ride_id").orderBy(
            *[F.col(column).asc_nulls_last() for column in (*COLUMNS[1:], "source_part")]
        )
        unique = accepted.withColumn("row_number", F.row_number().over(order)).where("row_number = 1")
        unique = unique.drop("row_number").persist()
        try:
            (
                unique.withColumn("year", F.year("started_at_local"))
                .withColumn("month", F.month("started_at_local"))
                .write.partitionBy("year", "month").parquet(str(output / "rides"))
            )
            rides.where("not valid").drop("valid").write.parquet(str(output / "quarantine"))
            total, valid_count = rides.agg(F.count("*"), F.count_if("valid")).first()
            accepted_count, unique_count = accepted.count(), unique.count()
            if not unique_count:
                raise ValueError("The Spark run contains no publishable rides")
            write_aggregates(unique, output)
            return {
                "rows_read": total,
                "rows_published": unique_count,
                "rows_rejected": total - valid_count,
                "duplicate_ride_ids": accepted_count - unique_count,
                "out_of_period": valid_count - accepted_count,
            }
        finally:
            unique.unpersist()
    finally:
        rides.unpersist()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--master", default="local[2]")
    parser.add_argument("--start", type=date.fromisoformat, help="Inclusive New York trip start date")
    parser.add_argument("--end", type=date.fromisoformat, help="Exclusive New York trip start date")
    parser.add_argument("--shuffle-partitions", type=int, default=8)
    args = parser.parse_args()
    if (args.start is None) != (args.end is None) or (args.start and args.start >= args.end):
        parser.error("provide both an inclusive start date and a later exclusive end date")
    if args.shuffle_partitions < 1:
        parser.error("shuffle partitions must be positive")
    output = args.output.resolve()
    if output.exists():
        parser.error("choose a new output directory for this run")
    output.parent.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    with TemporaryDirectory(dir=output.parent, prefix=".spark-") as workspace:
        workspace = Path(workspace)
        parts = extract_parts(args.archives, workspace)
        extraction_seconds = perf_counter() - start
        spark = (
            SparkSession.builder.appName("CitiFlow historical benchmark").master(args.master)
            .config("spark.sql.session.timeZone", "America/New_York")
            .config("spark.sql.shuffle.partitions", str(args.shuffle_partitions)).getOrCreate()
        )
        candidate = workspace / "candidate"
        try:
            counts = process(spark, parts, candidate, args.start, args.end)
        finally:
            spark.stop()
        result = {
            **counts, "csv_parts": len(parts), "extraction_seconds": extraction_seconds,
            "elapsed_seconds": perf_counter() - start,
            "archives": [str(path.resolve()) for path in args.archives],
        }
        if args.start is not None:
            result.update(period_start=args.start.isoformat(), period_end_exclusive=args.end.isoformat())
        (candidate / "run.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        # Expose the run only after all partitions, aggregates and the manifest exist.
        candidate.rename(output)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
