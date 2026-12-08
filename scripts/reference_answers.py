"""用本地合成 CSV 计算固定问题的参考值；不是 Fabric/agent 实测结果。"""

import argparse
import json
from collections import Counter
from pathlib import Path

from validate_workshop import ROOT, money, rows


def calculate(root: Path = ROOT):
    stores = {r["store_id"]: r for r in rows(root / "data" / "stores.csv")}
    products = {r["product_id"]: r for r in rows(root / "data" / "products.csv")}
    fridges = {r["fridge_id"]: r for r in rows(root / "data" / "fridges_freezers.csv")}
    sales = {}
    region_subtotal = Counter()
    totals = Counter()
    for row in rows(root / "data" / "sales.csv"):
        if "2026-04-22" <= row["sale_date"] <= "2026-05-21":
            sales[row["sale_id"]] = row
            totals["sale_count"] += 1
            for col in ("subtotal", "tax_total", "total"):
                totals[col] += money(row[col])
            region_subtotal[stores[row["store_id"]]["province"]] += money(row["subtotal"])
    if not sales:
        raise ValueError("参考问题只支持默认固定窗口；此数据无匹配销售，请同步问题/窗口后再计算。")
    profits = Counter()
    for row in rows(root / "data" / "sale_lines.csv"):
        if row["sale_id"] in sales:
            profits[stores[sales[row["sale_id"]]["store_id"]]["province"]] += money(row["profit"])
    waste = Counter()
    for row in rows(root / "data" / "wastage.csv"):
        if "2026-04-01" <= row["date"] <= "2026-05-21" and products[row["product_id"]]["storage_type"] == "frozen":
            waste[row["store_id"]] += money(row["cost_cny"])
    excursions = Counter()
    for row in rows(root / "telemetry" / "fridge_telemetry_1week.csv"):
        if row["event_time"][:10] == "2026-05-21" and float(row["temperature_c"]) > float(fridges[row["fridge_id"]]["max_safe_temp_c"]):
            excursions[row["store_id"]] += 1
    latest = {}
    for row in rows(root / "telemetry" / "truck_telemetry_1week.csv"):
        if row["event_time"] < "2026-05-22":
            if row["truck_id"] not in latest or row["event_time"] > latest[row["truck_id"]]["event_time"]:
                latest[row["truck_id"]] = row
    return {
        "basis": "Local synthetic CSV only; default seed=42, anchor=2026-05-21. Not cloud or agent validation.",
        "Q01": {"sale_count": totals["sale_count"],
                **{f"{col}_cny": f"{totals[col] / 100:.2f}" for col in ("subtotal", "tax_total", "total")}},
        "Q02": {region: {"profit_cny": f"{profits[region] / 100:.2f}",
                         "subtotal_cny": f"{region_subtotal[region] / 100:.2f}",
                         "margin": round(profits[region] / region_subtotal[region], 8)}
                for region in sorted(region_subtotal)},
        "Q03": [{"store_id": key, "cost_cny": f"{value / 100:.2f}"}
                for key, value in sorted(waste.items(), key=lambda item: (-item[1], item[0]))[:5]],
        "Q04": dict(Counter(r["unit_type"] for r in fridges.values())),
        "Q05": [{"store_id": key, "reading_count": value} for key, value in sorted(excursions.items(), key=lambda item: (-item[1], item[0]))[:5]],
        "Q06": {"active_trucks_in_sample": len(latest), "latest_event_time": max(r["event_time"] for r in latest.values())},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(calculate(args.root), ensure_ascii=False, indent=2))
