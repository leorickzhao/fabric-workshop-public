"""标准库离线回归；不加载 Azure SDK，不执行 Spark/DAX/云部署。"""

import ast
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zlib
from collections import Counter
from datetime import date
from functools import reduce
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
from urllib.parse import unquote
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
LEARNER_NARRATIVE = re.compile(
    r"澳洲|澳大利亚|上游|改编|本地化|原场景对应|Sydney|Melbourne|Brisbane|"
    r"Instructions第\d", re.I
)
AUTHOR_NOTES = re.compile(
    r"公开副本|Portal 步骤按|未用真实租户验证|本轮自检|本地实际结果|"
    r"本地静态检查不证明|当前未做云端验证|云上成功证据|尚需.*试走|"
    r"WorkshopRoot|\b[A-Z]:[\\/]|/(?:Users|home)/", re.I
)
sys.path.insert(0, str(ROOT / "scripts"))
from telemetry import EventSimulator
from validate_workshop import expected_columns, money, rows, validate, validate_date


def notebooks():
    return {p.name: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "notebooks").glob("*.ipynb")}


def documents():
    return list(ROOT.glob("*.md")) + [
        path for directory in ("docs", "infra", "KWagent")
        for path in (ROOT / directory).rglob("*.md")
    ]


def assignments(notebook):
    result = {}
    for cell in notebook["cells"]:
        text = "".join(cell["source"])
        if cell["cell_type"] != "code" or text.startswith("%"):
            continue
        tree = ast.parse(text)
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                try:
                    result[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    continue
    return result


def ddl_columns(notebook):
    values = assignments(notebook)
    tables = {}
    for statement in values["ddl"] + values["fact_ddl"]:
        match = re.fullmatch(r"CREATE TABLE IF NOT EXISTS (\w+) \((.*?)\) USING DELTA(?: PARTITIONED BY \(\w+\))?",
                             statement, re.S)
        if not match:
            raise AssertionError(f"Invalid DDL structure: {statement}")
        table, definition = match.groups()
        fields = {}
        # 只按换行末逗号分列，不拆开 DECIMAL(18,2)。
        for line in definition.strip().splitlines():
            column = re.fullmatch(
                r"\s*(?:`([^`]+)`|(\w+))\s+"
                r"(STRING|INT|DOUBLE|BOOLEAN|DATE|TIMESTAMP|DECIMAL\(\d+,\d+\))(?: NOT NULL)?,?",
                line,
            )
            if not column:
                raise AssertionError(f"Invalid column: {line}")
            fields[column[1] or column[2]] = column[3]
        lines = definition.strip().splitlines()
        if any(not line.rstrip().endswith(",") for line in lines[:-1]):
            raise AssertionError(f"Missing SQL comma in {table}")
        tables[table] = fields
    return tables


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class StaticContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.books = notebooks()
        cls.ddl = ddl_columns(cls.books["01_create_schema.ipynb"])

    def test_both_schema_routes_equivalent(self):
        self.assertEqual(self.ddl, ddl_columns(self.books["01_create_schema_nopart.ipynb"]))
        self.assertEqual(len(self.ddl), 27)
        self.assertEqual(self.ddl["fact_sales"]["sale_time"], "STRING")
        self.assertEqual(self.ddl["fact_sales"]["subtotal"], "DECIMAL(18,2)")
        for table in ("dim_store", "dim_warehouse", "dim_customer"):
            self.assertIn("province", self.ddl[table])
            self.assertNotIn("state", self.ddl[table])

    def test_all_csv_columns_and_types(self):
        mapping = assignments(self.books["02_ingest_csvs.ipynb"])["MAPPING"]
        headers = expected_columns()
        self.assertEqual(len(mapping), 27)
        for name, table in mapping.items():
            self.assertEqual(list(self.ddl[table]), headers[name], name)
            for row in rows(ROOT / "data" / f"{name}.csv"):
                for column, kind in self.ddl[table].items():
                    value = row[column]
                    if not value:
                        continue
                    if kind == "DATE":
                        date.fromisoformat(value)
                    elif kind == "INT":
                        int(value)
                    elif kind == "DOUBLE":
                        float(value)
                    elif kind.startswith("DECIMAL"):
                        if column == "tax_rate":
                            self.assertEqual(float(value), 0)
                        else:
                            money(value)
                    elif kind == "BOOLEAN":
                        self.assertIn(value.lower(), {"true", "false"})
                    elif kind == "TIMESTAMP":
                        validate_date(column, value)
        expected_regions = {"北京市", "上海市", "浙江省", "四川省", "湖北省", "陕西省", "广东省", "山东省"}
        for name in ("stores", "warehouses", "customers"):
            values = {row["province"] for row in rows(ROOT / "data" / f"{name}.csv")}
            self.assertTrue(values <= expected_regions, name)
        store_regions = {row["province"] for row in rows(ROOT / "data" / "stores.csv")}
        self.assertEqual(store_regions, expected_regions)
        xi_an = next(row for row in rows(ROOT / "data" / "stores.csv") if row["city"] == "西安")
        self.assertEqual(xi_an["province"], "陕西省")
        answers = json.loads((ROOT / "docs" / "reference-answers.json").read_text(encoding="utf-8"))
        self.assertEqual(set(answers["Q02"]), expected_regions)
        self.assertEqual(
            {row["warehouse_id"] for row in rows(ROOT / "data" / "warehouses.csv")},
            {"WH-BJ", "WH-SH", "WH-ZJ", "WH-SC", "WH-HB", "WH-SN", "WH-GD", "WH-SD"},
        )

    def test_semantic_columns_measures_relationships(self):
        model = assignments(self.books["03_build_semantic_model.ipynb"])
        renames = model["TABLE_RENAMES"]
        namespace = {}
        code = "".join(self.books["03_build_semantic_model.ipynb"]["cells"][9]["source"])
        tree = ast.parse(code)
        # 只执行纯重命名常量/函数，不执行 TOM 连接。
        safe = ast.Module(body=[node for node in tree.body if isinstance(node, (ast.Assign, ast.FunctionDef))], type_ignores=[])
        exec(compile(safe, "<pure-prettify>", "exec"), namespace)
        columns = {renames[table]: {namespace["prettify"](c) for c in cols} for table, cols in self.ddl.items()}
        columns["Date"] = {"Date", "Year", "Month", "Day", "Day Of Week", "Month Name", "Is Weekend", "Financial Year"}
        measures = {name for _, name, _, _, _ in model["MEASURES"]}
        for table, name, expr, fmt, _ in model["MEASURES"]:
            self.assertIn(table, columns)
            for match in re.finditer(r"(?:'([^']+)'|([A-Za-z]+))\[([^\]]+)\]", expr):
                self.assertIn(match[3], columns[match[1] or match[2]], f"{name}: {expr}")
            naked = re.sub(r"(?:'[^']+'|[A-Za-z]+)\[[^\]]+\]", "", expr)
            for ref in re.findall(r"\[([^\]]+)\]", naked):
                self.assertIn(ref, measures, f"{name}: unknown measure {ref}")
            self.assertNotIn("$", fmt)
            self.assertNotIn("AUD", expr + fmt)
        for left, lc, right, rc in model["RELATIONSHIPS"]:
            self.assertIn(lc, columns[left])
            self.assertIn(rc, columns[right])
        for table, categories in model["DATA_CATEGORIES"].items():
            for column in categories:
                self.assertIn(column, columns[table], f"{table}.{column}")
        for table in ("Warehouse", "Store", "Customer"):
            self.assertEqual(model["DATA_CATEGORIES"][table]["Province"], "StateOrProvince")
        profit = next(expr for _, name, expr, _, _ in model["MEASURES"] if name == "Profit Margin %")
        self.assertIn("[Total Subtotal]", profit)

    def test_safe_defaults_and_clean_notebooks(self):
        for name, book in self.books.items():
            self.assertEqual(assignments(book)["LAKEHOUSE"], "CCLakehouse")
            text = json.dumps(book, ensure_ascii=False)
            self.assertNotIn("_aud", text)
            self.assertNotIn("current_date()", text)
            self.assertNotIn('OVERWRITE = True', text)
            for cell in book["cells"]:
                if cell["cell_type"] == "code":
                    self.assertIsNone(cell["execution_count"])
                    self.assertEqual(cell["outputs"], [])
        self.assertIs(assignments(self.books["02_ingest_csvs.ipynb"])["ALLOW_TABLE_REPLACE"], False)
        self.assertIs(assignments(self.books["03_build_semantic_model.ipynb"])["CONFIRM_NEW_WORKSHOP_MODEL"], False)

    def test_rule_migration_and_license(self):
        rules = json.loads((ROOT / "ontology" / "rules.json").read_text(encoding="utf-8"))
        self.assertEqual(rules["ruleCount"], 19)
        self.assertEqual(len(rules["rules"]), 19)
        self.assertNotIn("_aud", json.dumps(rules))
        manifest = json.loads((ROOT / "docs" / "upstream-manifest.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(manifest["file_count"], 61)
        license_hash = next(f["sha256"] for f in manifest["files"] if f["path"] == "LICENSE")
        self.assertEqual(sha(ROOT / "LICENSE"), license_hash)

    def test_money_date_negative_cases(self):
        for value in ["NaN", "Infinity", "-0.01", "1.001"]:
            with self.assertRaises((ValueError, ArithmeticError)):
                money(value)
        for column, value in [("opened_date", "28/01/2023"), ("joined_date", "2026-02-30"),
                              ("event_time", "2026-05-21T00:00:00"), ("period_yyyymm", "2026-13")]:
            with self.assertRaises(ValueError):
                validate_date(column, value)
        self.assertEqual(money("0.01"), 1)

    def test_dry_run_does_not_import_azure(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp936"
        for script in ["fridge_telemetry_producer.py", "truck_telemetry_producer.py",
                       "test_fridge_EH.py", "test_truck_EH.py"]:
            result = subprocess.run([sys.executable, "-S", str(ROOT / "scripts" / script), "--cycles", "1"],
                                    check=True, capture_output=True, encoding="utf-8", env=env)
            events = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertTrue(events)
            self.assertIn("event_time", events[0])
            self.assertIn("离线完成", result.stderr)
        result = subprocess.run([sys.executable, str(ROOT / "scripts" / "truck_telemetry_producer.py"),
                                 "--cycles", "0"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_metadata_uses_current_names_and_boolean(self):
        metadata = json.loads((ROOT / "ontology" / "custom_attributes.json").read_text(encoding="utf-8"))
        for entity in metadata["entities"]:
            self.assertEqual(entity["backingTable"]["sqlDatabase"], "CCLakehouse")
        fridge = next(e for e in metadata["entities"] if e["name"] == "Fridge")
        self.assertEqual(fridge["additionalBackingTables"][0]["table"]["databaseName"], "CCRealtime")
        self.assertEqual(next(p["dataType"] for p in fridge["properties"] if p["name"] == "door_open"), "boolean")
        customer = next(e for e in metadata["entities"] if e["name"] == "Customer")
        region = next(p for p in customer["properties"] if p["name"] == "province")
        self.assertEqual(region["backingConfiguration"]["valueColumn"]["column"], "province")

    def test_local_document_links(self):
        for path in documents():
            text = path.read_text(encoding="utf-8")
            for url in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", text):
                if "://" in url or url.startswith("mailto:"):
                    continue
                relative, _, anchor = url.partition("#")
                target = path.parent / relative if relative else path
                self.assertTrue(target.exists(), f"{path.name}: broken link {url}")
                if anchor and target.suffix == ".md":
                    headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                    slugs = {re.sub(r"[^\w\u4e00-\u9fff -]", "", h.lower()).replace(" ", "-") for h in headings}
                    self.assertIn(anchor, slugs, f"{path.name}: unresolved anchor {url}")

    def test_learner_narrative(self):
        files = [ROOT / "README.md", ROOT / "Instructions.md", ROOT / "KW Prompt.txt",
                 ROOT / "KWagent" / "README.md", ROOT / "infra" / "README.md"]
        files += [p for p in (ROOT / "docs").rglob("*.md") if p.name != "upstream-provenance.md"]
        files += list((ROOT / "scripts").glob("*.py")) + list((ROOT / "KWagent").glob("*.py"))
        for path in files:
            self.assertNotRegex(path.read_text(encoding="utf-8"), LEARNER_NARRATIVE, str(path))
        for name, book in self.books.items():
            for cell in book["cells"]:
                self.assertNotRegex("".join(cell["source"]), LEARNER_NARRATIVE, name)

    def test_public_materials_address_learners(self):
        for path in documents():
            self.assertNotRegex(path.read_text(encoding="utf-8"), AUTHOR_NOTES, str(path))
        for name, book in self.books.items():
            for cell in book["cells"]:
                if cell["cell_type"] == "markdown":
                    self.assertNotRegex("".join(cell["source"]), AUTHOR_NOTES, name)
        for relative in ("README.md", "Instructions.md", "KWagent/README.md",
                         "docs/environment-setup.md", "infra/README.md"):
            self.assertIn("<repo-path>", (ROOT / relative).read_text(encoding="utf-8"))
        for relative, environment in (("Instructions.md", ".tools/producer-venv"),
                                      ("KWagent/README.md", ".venv")):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn(f"{environment}/bin/python", text)
            self.assertIn(environment.replace("/", "\\") + "\\Scripts\\python.exe", text)
        setup = (ROOT / "docs/environment-setup.md").read_text(encoding="utf-8")
        self.assertIn("PowerShell 7", setup)
        self.assertIn("nslookup", setup)
        self.assertIn("nc -vz", setup)

    def test_documented_script_paths_and_cli_flags(self):
        index = (ROOT / "docs" / "script-reference.md").read_text(encoding="utf-8")
        for path in (ROOT / "scripts").glob("*.py"):
            self.assertIn(path.name, index, f"Script missing from index: {path.name}")
        documents = [ROOT / "README.md", ROOT / "Instructions.md", ROOT / "KWagent" / "README.md",
                     ROOT / "docs" / "environment-setup.md", ROOT / "docs" / "script-reference.md"]
        shared = {"fridge_telemetry_producer.py", "truck_telemetry_producer.py",
                  "test_fridge_EH.py", "test_truck_EH.py"}
        command_count = 0
        for path in documents:
            text = path.read_text(encoding="utf-8")
            for block in re.findall(r"```(?:powershell|bash|shell)\n(.*?)```", text, re.S):
                for line in block.splitlines():
                    match = re.search(r"\b((?:scripts|KWagent)[\\/][\w.-]+\.(?:py|ps1))\b", line)
                    if not match:
                        continue
                    entry = ROOT / match[1].replace("\\", "/")
                    self.assertTrue(entry.is_file(), f"{path.name}: {match[1]}")
                    if entry.suffix == ".ps1":
                        command_count += 1
                        continue
                    source = ROOT / "scripts" / "telemetry.py" if entry.name in shared else entry
                    tree = ast.parse(source.read_text(encoding="utf-8"))
                    options = {
                        arg.value
                        for node in ast.walk(tree)
                        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "add_argument"
                        for arg in node.args
                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                    }
                    for option in re.findall(r"--[\w-]+", line):
                        self.assertIn(option, options, f"{path.name}: {entry.name} {option}")
                    command_count += 1
        self.assertGreater(command_count, 0)

    def test_editable_diagrams_and_asset_dispositions(self):
        assets = json.loads((ROOT / "docs" / "asset-register.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(a["disposition"] == "exclude" for a in assets), 8)
        allowed = [a for a in assets if a["disposition"] == "allow"]
        self.assertEqual(len(allowed), 2)
        for asset in allowed:
            path = ROOT / asset["path"]
            data = path.read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            metadata = {}
            offset = 8
            while offset < len(data):
                length = int.from_bytes(data[offset:offset + 4], "big")
                kind = data[offset + 4:offset + 8]
                payload = data[offset + 8:offset + 8 + length]
                if kind == b"IHDR":
                    width = int.from_bytes(payload[:4], "big")
                    height = int.from_bytes(payload[4:8], "big")
                    self.assertGreaterEqual(width, 2400)
                    self.assertAlmostEqual(width / height, 16 / 9, places=2)
                elif kind == b"tEXt":
                    key, value = payload.split(b"\0", 1)
                    metadata[key.decode("latin-1")] = value.decode("latin-1")
                elif kind == b"zTXt":
                    key, compressed = payload.split(b"\0", 1)
                    self.assertEqual(compressed[0], 0)
                    metadata[key.decode("latin-1")] = zlib.decompress(compressed[1:]).decode("latin-1")
                offset += length + 12
            self.assertIn("mxGraphModel", metadata)
            tree = ElementTree.fromstring(unquote(metadata["mxGraphModel"]))
            self.assertNotRegex(" ".join(c.get("value", "") for c in tree.iter()), LEARNER_NARRATIVE)
            self.assertNotRegex(" ".join(c.get("value", "") for c in tree.iter()), AUTHOR_NOTES)
            cells = tree.findall(".//mxCell")
            self.assertGreater(len(cells), 20)
            self.assertEqual(len({c.get("id") for c in cells}), len(cells))
            self.assertTrue(any(c.get("edge") == "1" for c in cells))
            self.assertEqual(asset["sha256"], sha(path))

    def test_offline_infra_contract(self):
        template = (ROOT / "infra" / "modules" / "eventhubs.bicep").read_text(encoding="utf-8")
        self.assertIn("publicNetworkAccess: 'Disabled'", template)
        self.assertIn("disableLocalAuth: true", template)
        self.assertIn("minimumTlsVersion: '1.2'", template)
        env = (ROOT / "scripts" / ".env.example").read_text(encoding="utf-8")
        for kind in ("fridge", "truck"):
            self.assertIn(f"cc-{kind}-telemetry", template)
            self.assertIn(f"cc-{kind}-telemetry", env)
        script = (ROOT / "scripts" / "validate_infra.ps1").read_text(encoding="utf-8")
        self.assertNotRegex(script, r"(?m)^\s*(?:&\s*)?az\s+(login|deployment|account)")
        for file in (ROOT / "infra").rglob("*.bicep"):
            self.assertNotIn("listKeys(", file.read_text(encoding="utf-8"))


class Notebook02ImportContracts(unittest.TestCase):
    class TimestampType:
        pass

    class StringType:
        pass

    @classmethod
    def setUpClass(cls):
        cells = notebooks()["02_ingest_csvs.ipynb"]["cells"]
        sources = ["".join(cell["source"]) for cell in cells if cell["cell_type"] == "code"]
        cls.parameters = next(source for source in sources if "ALLOW_TABLE_REPLACE =" in source)
        source = next(source for source in sources if "def load(" in source)
        node = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == "load")
        cls.load_code = compile(ast.Module(body=[node], type_ignores=[]), "<notebook-02-load>", "exec")

    def importer(self, verify=False, fields=None):
        if fields is None:
            fields = [
                ("departure_time", self.TimestampType()),
                ("sale_time", self.StringType()),
                ("duration", object()),
            ]
        schema = SimpleNamespace(fields=[
            SimpleNamespace(name=name, dataType=kind, nullable=True) for name, kind in fields
        ])
        raw = MagicMock(name="raw")
        raw.columns = [field.name for field in schema.fields]
        raw.filter.return_value.limit.return_value.count.return_value = 0
        typed = raw.select.return_value.cache.return_value
        typed.count.return_value = 3
        target = MagicMock(name="target")
        target.schema = schema
        actual = MagicMock(name="actual")
        actual.count.return_value = 3
        spark = MagicMock(name="spark")
        spark.read.option.return_value = spark.read
        spark.read.csv.return_value = raw
        spark.table.side_effect = [target, actual]
        columns = {field.name: MagicMock(name=field.name) for field in schema.fields}
        functions = MagicMock(name="functions")
        functions.col.side_effect = columns.__getitem__
        output = Mock()
        namespace = {
            "spark": spark, "F": functions, "reduce": reduce, "print": output,
            "TimestampType": self.TimestampType, "StringType": self.StringType,
            "RAW_PATH": "Files/CC/raw", "VERIFY_FULL_CONTENT": verify,
        }
        exec(self.load_code, namespace)
        return SimpleNamespace(load=namespace["load"], spark=spark, raw=raw, typed=typed,
                               actual=actual, columns=columns, functions=functions,
                               fields=schema.fields, output=output)

    def test_default_guard_stops_before_spark_access(self):
        spark = MagicMock(name="spark")
        namespace = {"spark": spark}
        with self.assertRaisesRegex(RuntimeError, "ALLOW_TABLE_REPLACE"):
            exec(compile(self.parameters, "<notebook-02-parameters>", "exec"), namespace)
        self.assertIs(namespace["VERIFY_FULL_CONTENT"], False)
        spark.conf.set.assert_not_called()
        spark.sql.assert_not_called()

    def test_timestamp_selection_and_other_casts(self):
        ctx = self.importer()
        ctx.load("trips", "fact_trips")

        departure = ctx.columns["departure_time"]
        sale_time = ctx.columns["sale_time"]
        duration = ctx.columns["duration"]
        parsed = ctx.functions.to_timestamp.return_value
        ctx.functions.to_timestamp.assert_called_once_with(
            departure, "yyyy-MM-dd'T'HH:mm[:ss[.SSSSSSSSS]]XXX"
        )
        departure.cast.assert_not_called()
        sale_time.cast.assert_called_once_with(ctx.fields[1].dataType)
        duration.cast.assert_called_once_with(ctx.fields[2].dataType)
        ctx.raw.select.assert_called_once_with(
            parsed.alias.return_value,
            sale_time.cast.return_value.alias.return_value,
            duration.cast.return_value.alias.return_value,
        )
        ctx.spark.read.csv.assert_called_once_with("Files/CC/raw/trips.csv")
        ctx.typed.write.mode.assert_called_once_with("overwrite")
        writer = ctx.typed.write.mode.return_value.option
        writer.assert_called_once_with("overwriteSchema", False)
        writer.return_value.saveAsTable.assert_called_once_with("fact_trips")
        ctx.typed.unpersist.assert_called_once_with()

    def test_invalid_timestamp_stops_before_write(self):
        ctx = self.importer(fields=[("departure_time", self.TimestampType())])
        ctx.raw.filter.return_value.limit.return_value.count.return_value = 1
        with self.assertRaisesRegex(ValueError, "invalid cast"):
            ctx.load("trips", "fact_trips")

        departure = ctx.columns["departure_time"]
        parsed = ctx.functions.to_timestamp.return_value
        departure.isNotNull.return_value.__and__.assert_called_once_with(parsed.isNull.return_value)
        ctx.raw.filter.assert_called_once_with(departure.isNotNull.return_value.__and__.return_value)
        ctx.raw.select.assert_not_called()
        ctx.spark.table.assert_called_once_with("fact_trips")

    def test_count_only_and_full_content_modes(self):
        for verify in (False, True):
            with self.subTest(full_content=verify):
                ctx = self.importer(verify=verify)
                ctx.typed.exceptAll.return_value.limit.return_value.count.return_value = 0
                ctx.actual.exceptAll.return_value.limit.return_value.count.return_value = 0
                ctx.load("trips", "fact_trips")
                label = "full content" if verify else "count only"
                ctx.output.assert_called_once_with(f"fact_trips: 3 rows ({label} verified)")
                if verify:
                    ctx.typed.exceptAll.assert_called_once_with(ctx.actual)
                    ctx.actual.exceptAll.assert_called_once_with(ctx.typed)
                else:
                    ctx.typed.exceptAll.assert_not_called()
                    ctx.actual.exceptAll.assert_not_called()
                ctx.typed.unpersist.assert_called_once_with()

    def test_mismatches_and_write_failures_release_cache(self):
        with self.subTest("same count and distinct values, different duplicates"):
            source = Counter(["A", "A", "B"])
            written = Counter(["A", "B", "B"])
            self.assertEqual(set(source), set(written))
            self.assertEqual(sum(source.values()), sum(written.values()))
            ctx = self.importer(verify=True)
            ctx.typed.exceptAll.return_value.limit.return_value.count.return_value = sum(
                (source - written).values()
            )
            ctx.actual.exceptAll.return_value.limit.return_value.count.return_value = sum(
                (written - source).values()
            )
            with self.assertRaisesRegex(RuntimeError, "content differs"):
                ctx.load("trips", "fact_trips")
            ctx.typed.exceptAll.assert_called_once_with(ctx.actual)
            ctx.typed.unpersist.assert_called_once_with()

        with self.subTest("reverse comparison detects a mismatch"):
            ctx = self.importer(verify=True)
            ctx.typed.exceptAll.return_value.limit.return_value.count.return_value = 0
            ctx.actual.exceptAll.return_value.limit.return_value.count.return_value = 1
            with self.assertRaisesRegex(RuntimeError, "content differs"):
                ctx.load("trips", "fact_trips")
            ctx.actual.exceptAll.assert_called_once_with(ctx.typed)
            ctx.typed.unpersist.assert_called_once_with()

        with self.subTest("written row count differs"):
            ctx = self.importer(verify=True)
            ctx.actual.count.return_value = 2
            with self.assertRaisesRegex(RuntimeError, "wrote 2, expected 3"):
                ctx.load("trips", "fact_trips")
            ctx.typed.exceptAll.assert_not_called()
            ctx.typed.unpersist.assert_called_once_with()

        for stage in ("write", "comparison"):
            with self.subTest(f"{stage} raises"):
                ctx = self.importer(verify=True)
                if stage == "write":
                    ctx.typed.write.mode.return_value.option.return_value.saveAsTable.side_effect = RuntimeError(stage)
                else:
                    ctx.typed.exceptAll.side_effect = RuntimeError(stage)
                with self.assertRaisesRegex(RuntimeError, stage):
                    ctx.load("trips", "fact_trips")
                ctx.typed.unpersist.assert_called_once_with()


class GeneratedContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / ".tools").mkdir(exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(prefix="localization-tests-", dir=ROOT / ".tools")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.copy = Path(cls.temp.name) / "same"
        cls.shifted = Path(cls.temp.name) / "shifted"
        for output, anchor in [(cls.copy, "2026-05-21"), (cls.shifted, "2027-01-15")]:
            subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_data.py"),
                            "--output-root", str(output), "--seed", "42", "--anchor-date", anchor],
                           check=True, stdout=subprocess.DEVNULL)

    def test_reproducibility_all_29_files(self):
        files = list((ROOT / "data").glob("*.csv")) + list((ROOT / "telemetry").glob("*.csv"))
        self.assertEqual(len(files), 29)
        for path in files:
            self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"), path.name)
            self.assertEqual(sha(path), sha(self.copy / path.relative_to(ROOT)), path.name)

    def test_keys_dates_currency_and_telemetry(self):
        report = validate(self.copy)
        self.assertTrue(report["passed"], report)
        self.assertEqual(len(report["counts"]), 29)

    def test_shifted_anchor_full_contract(self):
        report = validate(self.shifted, date(2027, 1, 15))
        self.assertTrue(report["passed"], report)
        row = next(rows(self.shifted / "data" / "store_stock.csv"))
        self.assertLessEqual(date.fromisoformat(row["last_restocked_date"]), date(2027, 1, 15))

    def test_validator_detects_duplicate_orphan_invalid_date_and_amount(self):
        edits = {
            "stores": lambda data: (data[0].update(opened_date="28/01/2023"), data.append(data[0].copy())),
            "products": lambda data: data[0].update(supplier_id="MISSING"),
            "sales": lambda data: data[0].update(total="0.00"),
        }
        originals = {}
        try:
            for name, mutate in edits.items():
                path = self.copy / "data" / f"{name}.csv"
                originals[path] = path.read_bytes()
                data = list(rows(path))
                mutate(data)
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(data[0]))
                    writer.writeheader()
                    writer.writerows(data)
            report = validate(self.copy)
            self.assertFalse(report["passed"])
            for check in ["primary_key", "foreign_key", "date_or_amount", "sales_reconciliation"]:
                self.assertIn(check, report["errors"])
        finally:
            for path, content in originals.items():
                path.write_bytes(content)


if __name__ == "__main__":
    unittest.main()
