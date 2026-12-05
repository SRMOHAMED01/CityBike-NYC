import os
from datetime import date
from zipfile import ZipFile

import pytest

pytest.importorskip('pyspark')
from src.batch.pipeline import COLUMNS, extract_parts


def test_extract_parts_writes_only_safe_generated_paths(tmp_path):
    path = tmp_path / "source.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("../../escaped.csv", ",".join(COLUMNS))
        archive.writestr("__MACOSX/metadata.csv", "bad")
        archive.writestr("source.csv", ",".join(COLUMNS))
    result = extract_parts([path], tmp_path)
    assert len(result) == 1
    assert os.path.basename(result[0]) == "0000-0000.csv"
    assert not (tmp_path / "escaped.csv").exists()


@pytest.mark.skipif(os.environ.get("CITIFLOW_SPARK_TEST") != "1", reason="requires Linux Spark")
def test_partitioned_parquet(tmp_path):
    from pyspark.sql import SparkSession

    from src.batch.pipeline import process

    csv_path = tmp_path / "rides.csv"
    row = "r1,classic_bike,2026-04-06 07:01,2026-04-06 07:15,A,0001.01,B,0002.02,40.7,-74,40.7,-74,member"
    outside = row.replace("r1,", "outside,", 1).replace("2026-04-06", "2026-03-31")
    csv_path.write_text(
        "\n".join([",".join(COLUMNS), row, row, row.replace("member", "invalid"), outside]) + "\n",
        encoding="utf-8",
    )
    spark = SparkSession.builder.master("local[2]").config("spark.sql.shuffle.partitions", "2").getOrCreate()
    try:
        output = tmp_path / "result"
        counts = process(spark, [str(csv_path)], output, date(2026, 4, 1), date(2026, 5, 1))
        assert counts == {
            "rows_read": 4, "rows_published": 1, "rows_rejected": 1, "duplicate_ride_ids": 1,
            "out_of_period": 1,
        }
        assert (output / "rides" / "year=2026" / "month=4").is_dir()
    finally:
        spark.stop()
