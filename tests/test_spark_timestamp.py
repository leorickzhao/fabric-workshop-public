"""Optional local Spark regression for the notebook's timestamp format."""

import ast
import importlib.util
import json
import os
import shutil
import unittest
from pathlib import Path


HAS_SPARK = importlib.util.find_spec("pyspark") is not None
HAS_JAVA = bool(shutil.which("java") or os.environ.get("JAVA_HOME"))


@unittest.skipUnless(HAS_SPARK and HAS_JAVA, "requires local PySpark and Java")
class TimestampParsingContracts(unittest.TestCase):
    def test_minute_second_and_fractional_timestamps(self):
        from pyspark.sql import SparkSession, functions as F

        notebook = Path(__file__).resolve().parents[1] / "notebooks" / "02_ingest_csvs.ipynb"
        cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
        source = next("".join(cell["source"]) for cell in cells if "def load(" in "".join(cell["source"]))
        call = next(
            node for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "to_timestamp"
        )
        pattern = ast.literal_eval(call.args[1])
        spark = (SparkSession.builder.master("local[1]")
                 .appName("notebook-timestamp-regression")
                 .config("spark.ui.enabled", "false")
                 .config("spark.sql.session.timeZone", "UTC")
                 .config("spark.sql.ansi.enabled", "true")
                 .getOrCreate())
        self.addCleanup(spark.stop)
        cases = [
            ("2026-01-01T11:36+00:00", "2026-01-01 11:36:00.000000"),
            ("2026-01-01T11:36:45+00:00", "2026-01-01 11:36:45.000000"),
            ("2026-01-01T11:36:45.123456+00:00", "2026-01-01 11:36:45.123456"),
            ("2026-01-01T11:36:45.1Z", "2026-01-01 11:36:45.100000"),
            ("2026-01-01T11:36:45.123456789Z", "2026-01-01 11:36:45.123456"),
        ]
        frame = spark.createDataFrame(cases, ["value", "expected"])
        actual = frame.select(
            "expected",
            F.date_format(F.to_timestamp("value", pattern), "yyyy-MM-dd HH:mm:ss.SSSSSS").alias("actual"),
        ).collect()
        for row in actual:
            self.assertEqual(row.actual, row.expected)
