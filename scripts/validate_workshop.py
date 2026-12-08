"""只读校验本地课程数据；不登录、不发送遥测、不调用 Fabric。"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from workshop_config import CAPITALS, DEFAULT_ANCHOR

ROOT = Path(__file__).resolve().parent.parent
KEYS = {
    "warehouses": ("warehouse_id",), "stores": ("store_id",),
    "fridges_freezers": ("fridge_id",), "suppliers": ("supplier_id",),
    "products": ("product_id",), "trucks": ("truck_id",), "drivers": ("driver_id",),
    "routes": ("route_id",), "forklifts": ("forklift_id",), "employees": ("employee_id",),
    "customers": ("customer_id",), "campaigns": ("campaign_id",), "promotions": ("promotion_id",),
    "store_stock": ("store_id", "product_id"), "inwards_goods": ("receipt_id",),
    "shipments": ("shipment_id",), "shipment_lines": ("shipment_id", "product_id"),
    "pick_events": ("pick_id",), "trips": ("trip_id",), "sales": ("sale_id",),
    "sale_lines": ("sale_id", "product_id"), "employee_skills": ("skill_record_id",),
    "performance_kpis": ("employee_id", "period_yyyymm"), "training_records": ("training_id",),
    "campaign_performance": ("campaign_id", "date"), "energy_consumption": ("store_id", "date"),
    "wastage": ("wastage_id",),
}
TARGETS = {
    "warehouse_id": "warehouses", "home_warehouse_id": "warehouses", "origin_warehouse_id": "warehouses",
    "store_id": "stores", "destination_store_id": "stores", "fridge_id": "fridges_freezers",
    "supplier_id": "suppliers", "product_id": "products", "truck_id": "trucks", "driver_id": "drivers",
    "route_id": "routes", "employee_id": "employees", "worker_employee_id": "employees",
    "salesperson_employee_id": "employees", "manager_employee_id": "employees",
    "customer_id": "customers", "campaign_id": "campaigns", "sale_id": "sales", "shipment_id": "shipments",
}
OPTIONAL = {("sales", "customer_id"), ("employees", "manager_employee_id")}
MONEY = {"unit_cost", "unit_price", "line_total", "line_tax", "profit", "subtotal", "tax_total",
         "total", "base_salary_cny", "budget_cny", "revenue_cny", "cost_cny", "promo_price"}


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def money(value):
    amount = Decimal(value)
    if not amount.is_finite() or amount < 0 or amount != amount.quantize(Decimal("0.01")):
        raise ValueError(f"Invalid CNY amount: {value}")
    return int(amount * 100)


def validate_date(column, value):
    if not value:
        raise ValueError("empty date")
    if column == "period_yyyymm":
        if not re.fullmatch(r"\d{4}-\d{2}", value):
            raise ValueError("month must be YYYY-MM")
        date.fromisoformat(value + "-01")
    elif column.endswith("_time") and column != "sale_time":
        timestamp = datetime.fromisoformat(value)
        if timestamp.utcoffset() is None or timestamp.utcoffset().total_seconds() != 0:
            raise ValueError("timestamp must be UTC")
    else:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError("date must be ISO YYYY-MM-DD")
        date.fromisoformat(value)


def expected_columns():
    baseline = json.loads((ROOT / "docs" / "upstream-contract.json").read_text(encoding="utf-8-sig"))
    localized_columns = {"state": "province"}
    return {Path(name).stem: [localized_columns.get(col, col).replace("_aud", "_cny")
                              for col in value["columns"]]
            for name, value in baseline["csv"].items()}


def validate(root=ROOT, anchor=DEFAULT_ANCHOR):
    errors = Counter()
    examples = {}
    counts = {}
    keys = {}
    dimensions = {}

    def fail(check, detail):
        errors[check] += 1
        examples.setdefault(check, detail)

    headers = expected_columns()
    for name in KEYS:
        path = root / "data" / f"{name}.csv"
        if not path.is_file():
            fail("missing_file", str(path))
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != headers[name]:
                fail("columns", name)
                continue
        unique = set()
        dimension_rows = {}
        count = 0
        for row in rows(path):
            count += 1
            key = tuple(row[col] for col in KEYS[name])
            if not all(key) or key in unique:
                fail("primary_key", f"{name}: {key}")
            unique.add(key)
            if len(KEYS[name]) == 1 and name not in {"sales", "shipments", "pick_events", "inwards_goods",
                                                     "trips", "wastage", "employee_skills", "training_records"}:
                dimension_rows[key[0]] = row
            for column, value in row.items():
                if column is None or value is None:
                    fail("malformed_row", f"{name}: {key}")
                    continue
                try:
                    if column.endswith("_date") or column in {"date", "date_of_birth", "license_issued", "period_yyyymm",
                                                             "departure_time", "arrival_time"}:
                        validate_date(column, value)
                    if column in MONEY:
                        money(value)
                except (ValueError, ArithmeticError) as error:
                    fail("date_or_amount", f"{name}.{column}: {value!r} ({error})")
            if name in {"stores", "warehouses"}:
                city = next((c for c in CAPITALS if c[1] == row["province"]), None)
                if city is None or row["city"] != city[0]:
                    fail("geography", f"{name}: {key} has invalid region/city")
                elif not (abs(float(row["latitude"]) - city[3]) < 0.3 and
                          abs(float(row["longitude"]) - city[4]) < 0.3):
                    fail("geography", f"{name}: {key} outside synthetic city bounds")
            if name == "products" and (row["storage_type"] not in {"chilled", "frozen", "ambient"}
                                       or Decimal(row["tax_rate"]) != 0):
                fail("product_contract", row["product_id"])
            if name == "sales":
                try:
                    if not anchor - (DEFAULT_ANCHOR - date(2026, 4, 1)) <= date.fromisoformat(row["sale_date"]) <= anchor:
                        fail("sales_window", row["sale_id"])
                except ValueError:
                    fail("sales_window", row["sale_id"])
            if name == "performance_kpis" and not 0 <= float(row["kpi_score"]) <= 100:
                fail("kpi_range", row["employee_id"])
        if count == 0:
            fail("empty_table", name)
        keys[name] = unique
        counts[name] = count
        if dimension_rows:
            dimensions[name] = dimension_rows

    actual_files = {p.stem for p in (root / "data").glob("*.csv")}
    if actual_files != set(KEYS):
        fail("file_set", f"historical files differ: {actual_files ^ set(KEYS)}")
    for name in KEYS:
        if name not in counts:
            continue
        for row in rows(root / "data" / f"{name}.csv"):
            for column, target in TARGETS.items():
                if column not in row or KEYS.get(name) == (column,):
                    continue
                value = row[column]
                if not value and (name, column) in OPTIONAL:
                    continue
                if (value,) not in keys.get(target, set()):
                    fail("foreign_key", f"{name}.{column}={value!r} -> {target}")
            if name == "employees":
                location_target = {"Store": "stores", "Warehouse": "warehouses"}.get(row["location_type"])
                if location_target and (row["location_id"],) not in keys.get(location_target, set()):
                    fail("employee_location", row["employee_id"])
                elif not location_target and (row["location_type"], row["location_id"]) != ("Head Office", "HEAD-OFFICE"):
                    fail("employee_location", row["employee_id"])

    if counts.get("stores") != 22 or counts.get("warehouses") != 8:
        fail("scenario_counts", "requires 22 stores and 8 warehouses")
    expected_stores = {"北京市": 4, "上海市": 4, "浙江省": 3, "四川省": 3, "湖北省": 2,
                       "陕西省": 2, "广东省": 2, "山东省": 2}
    if Counter(row["province"] for row in dimensions.get("stores", {}).values()) != expected_stores:
        fail("store_regions", "region distribution differs")
    if {r["province"] for r in dimensions.get("warehouses", {}).values()} != set(expected_stores):
        fail("warehouse_regions", "requires 8 unique regions")

    # 以分累计，避免二进制浮点造成误判；阈值为 1 分。
    sale_sums = defaultdict(lambda: [0, 0])
    for row in rows(root / "data" / "sale_lines.csv"):
        try:
            total, tax = money(row["line_total"]), money(row["line_tax"])
            if abs(total - int(row["qty"]) * money(row["unit_price"])) > 1:
                fail("sale_line_amount", row["sale_id"])
            sale_sums[row["sale_id"]][0] += total
            sale_sums[row["sale_id"]][1] += tax
        except (ValueError, ArithmeticError):
            fail("sale_line_amount", row["sale_id"])
    for row in rows(root / "data" / "sales.csv"):
        try:
            sums = sale_sums.get(row["sale_id"])
            subtotal, tax, total = [money(row[col]) for col in ("subtotal", "tax_total", "total")]
            if sums is None or abs(sums[0] - subtotal) > 1 or abs(sums[1] - tax) > 1 or abs(subtotal + tax - total) > 1:
                fail("sales_reconciliation", row["sale_id"])
        except (ValueError, ArithmeticError):
            fail("sales_reconciliation", row["sale_id"])

    for kind, step, id_col, target in [("fridge", 300, "fridge_id", "fridges_freezers"),
                                      ("truck", 1800, "truck_id", "trucks")]:
        name = f"{kind}_telemetry_1week"
        path = root / "telemetry" / f"{name}.csv"
        if not path.is_file():
            fail("missing_file", str(path))
            continue
        seen = set()
        total = 0
        for row in rows(path):
            total += 1
            if list(row) != headers[name]:
                fail("telemetry_columns", name)
                break
            key = (row["event_time"], row[id_col])
            if key in seen:
                fail("telemetry_primary_key", str(key))
            seen.add(key)
            try:
                validate_date("event_time", row["event_time"])
                day = datetime.fromisoformat(row["event_time"]).date()
                if not 0 <= (anchor - day).days < 7:
                    fail("telemetry_window", row["event_time"])
            except ValueError:
                fail("telemetry_date", row["event_time"])
            for col in (id_col, "store_id") if kind == "fridge" else (id_col, "origin_warehouse_id", "destination_store_id"):
                if (row[col],) not in keys.get(TARGETS[col], set()):
                    fail("telemetry_foreign_key", f"{name}.{col}={row[col]}")
            if kind == "fridge":
                fridge = dimensions.get("fridges_freezers", {}).get(row["fridge_id"])
                if fridge and fridge["store_id"] != row["store_id"]:
                    fail("fridge_store_binding", row["fridge_id"])
                if not 0 <= float(row["humidity_pct"]) <= 100:
                    fail("humidity", row["fridge_id"])
            elif not (18 <= float(row["latitude"]) <= 54 and 73 <= float(row["longitude"]) <= 136
                      and 0 <= float(row["progress_pct"]) <= 100):
                fail("truck_position", row["truck_id"])
        count_items = counts.get(target, 0) if kind == "fridge" else sum(
            r["status"] == "Active" for r in dimensions.get("trucks", {}).values())
        if total != count_items * 7 * 86400 // step:
            fail("telemetry_count", name)
        counts[name] = total
    return {"passed": not errors, "counts": counts, "errors": dict(errors), "examples": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--anchor-date", type=date.fromisoformat, default=DEFAULT_ANCHOR)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = validate(args.root, args.anchor_date)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"{'PASS' if report['passed'] else 'FAIL'}: {len(report['counts'])} CSV files")
        for check, count in report["errors"].items():
            print(f"{check}: {count}; example={report['examples'][check]}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
