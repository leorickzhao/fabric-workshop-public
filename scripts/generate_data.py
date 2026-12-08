"""生成澄川会员生鲜超市的 27 张历史表与两份静态遥测；不连接云服务。"""

from __future__ import annotations

import csv
import argparse
import math
import random
from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path

from workshop_config import (
    DEFAULT_ANCHOR, DEFAULT_SEED, CAPITALS, STORE_SITES,
    SUPPLIER_NAMES, CATEGORIES, FIRST_NAMES, LAST_NAMES,
)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
parser.add_argument("--anchor-date", type=date.fromisoformat, default=DEFAULT_ANCHOR)
parser.add_argument("--output-root", type=Path, default=Path(__file__).resolve().parent.parent)
args = parser.parse_args()
random.seed(args.seed)
DATE_SHIFT = args.anchor_date - DEFAULT_ANCHOR
OUT = args.output_root / "data"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# 城市、配送区域和合成坐标见 workshop_config.py
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 输出与日期辅助函数
# ---------------------------------------------------------------------------

def write_csv(name: str, header: list[str], rows: list[list]):
    path = OUT / f"{name}.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        for row in rows:
            shifted = []
            for col, value in zip(header, row):
                if value and (col.endswith("_date") or col in {"date", "license_issued"}):
                    value = (date.fromisoformat(value) + DATE_SHIFT).isoformat()
                elif value and col in {"departure_time", "arrival_time"}:
                    value = (datetime.fromisoformat(value) + DATE_SHIFT).isoformat(timespec="minutes")
                shifted.append(value)
            w.writerow(shifted)
    print(f"  wrote {path.name}: {len(rows):,} rows")


def jitter(value: float, pct: float = 0.001) -> float:
    return round(value + random.uniform(-pct, pct), 6)


def date_range(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


# ---------------------------------------------------------------------------
# 1. 配送仓：每个配送区域一个
# ---------------------------------------------------------------------------

print("Warehouses...")
warehouses = []
WAREHOUSE_ID_BY_REGION = {}
for i, (city, region, region_code, lat, lon) in enumerate(CAPITALS, start=1):
    wid = f"WH-{region_code}"
    WAREHOUSE_ID_BY_REGION[region] = wid
    warehouses.append([
        wid,
        f"澄川{city}配送中心",
        region,
        f"{city}教学物流园模拟路{random.randint(10, 500)}号",
        city,
        jitter(lat + random.uniform(-0.15, 0.15), 0.0001),
        jitter(lon + random.uniform(-0.15, 0.15), 0.0001),
        random.randint(8000, 25000),                # size_sqm
        random.choice(["Ambient", "Chilled", "Multi-temp"]),
        f"WH-MGR-{i:03d}",                          # 员工生成后回填真实经理键
    ])
write_csv("warehouses",
    ["warehouse_id", "name", "province", "address", "city",
     "latitude", "longitude", "size_sqm", "warehouse_type", "manager_employee_id"],
    warehouses)


# ---------------------------------------------------------------------------
# 2. 门店
# ---------------------------------------------------------------------------

print("Stores...")
stores = []
store_lookup = []  # 后续使用的门店键、配送码与坐标
sid_counter = 1
for city, region, _region_code, lat, lon in CAPITALS:
    for site_name, address in STORE_SITES[city]:
        store_id = f"STR-{sid_counter:04d}"
        slat = jitter(lat + random.uniform(-0.05, 0.05), 0.0001)
        slon = jitter(lon + random.uniform(-0.05, 0.05), 0.0001)
        stores.append([
            store_id,
            f"澄川{site_name}",
            site_name,
            city,
            region,
            address,
            f"{random.randint(100000, 899999)}",    # 模拟六位邮编
            slat,
            slon,
            random.randint(2500, 6500),             # size_sqm
            (date(2008, 1, 1) + timedelta(days=random.randint(0, 6000))).isoformat(),
            f"STR-MGR-{sid_counter:03d}",
        ])
        store_lookup.append((store_id, region, slat, slon))
        sid_counter += 1
write_csv("stores",
    ["store_id", "name", "site_name", "city", "province", "address", "postcode",
     "latitude", "longitude", "size_sqm", "opened_date", "manager_employee_id"],
    stores)


# ---------------------------------------------------------------------------
# 3. 冷藏柜与冷冻柜（业务物联网）
# ---------------------------------------------------------------------------

print("Fridges & freezers...")
fridges = []
fridge_lookup = []  # (fridge_id, store_id, type)
FRIDGE_MODELS = [
    ("ChillMaster 5000", "fridge", 1, 4),
    ("ChillMaster Pro",  "fridge", 0, 5),
    ("DeepFreeze X1",    "freezer", -22, -18),
    ("DeepFreeze X2",    "freezer", -25, -19),
    ("ArcticAir Walk-In","freezer", -24, -18),
]
CODE_NAMES = ["Penguin","Yeti","Glacier","Iceberg","Tundra","Frost","Blizzard","Snowy",
              "Polar","Aurora","Crystal","Avalanche","Cryo","Boreal","Igloo","Nimbus"]

fid_counter = 1
for s in stores:
    store_id = s[0]
    # 每店 8–14 台
    for _ in range(random.randint(8, 14)):
        model, type_, min_t, max_t = random.choice(FRIDGE_MODELS)
        code = f"{random.choice(CODE_NAMES)}-{random.randint(1, 99):02d}"
        fid = f"FRG-{fid_counter:05d}"
        fridges.append([
            fid, store_id, code, type_, model,
            min_t, max_t,
            (date(2018, 1, 1) + timedelta(days=random.randint(0, 2900))).isoformat(),
            random.choice(["operational","operational","operational","maintenance"]),
        ])
        fridge_lookup.append((fid, store_id, type_, min_t, max_t))
        fid_counter += 1
write_csv("fridges_freezers",
    ["fridge_id","store_id","code_name","unit_type","model",
     "min_safe_temp_c","max_safe_temp_c","install_date","status"],
    fridges)


# ---------------------------------------------------------------------------
# 4. 合成供应商
# ---------------------------------------------------------------------------

print("Suppliers...")
suppliers = []
for i, (name, country) in enumerate(SUPPLIER_NAMES, start=1):
    suppliers.append([
        f"SUP-{i:03d}", name, country,
        f"supplier{i}@example.com",
        random.randint(1, 21),                       # lead_time_days
        round(random.uniform(0.85, 0.99), 3),        # quality_score
        random.choice(["Tier 1","Tier 2","Tier 3"]),
    ])
write_csv("suppliers",
    ["supplier_id","name","country","contact_email","lead_time_days","quality_score","tier"],
    suppliers)


# ---------------------------------------------------------------------------
# 5. 家庭大包装商品
# ---------------------------------------------------------------------------

print("Products...")
products = []
pid = 1
for cat, (storage, items) in CATEGORIES.items():
    for item in items:
        sku = f"SKU{pid:06d}"
        cost = round(random.uniform(6.0, 120.0), 2)
        margin = random.uniform(0.20, 0.45)
        unit_price = round(cost * (1 + margin), 2)
        is_chilled = storage == "chilled"
        is_frozen = storage == "frozen"
        tax_rate = 0.0  # 教学模型不模拟税务，不能当中国税法
        products.append([
            f"PRD-{pid:04d}", sku, item, cat, storage,
            cost, unit_price, tax_rate,
            "true" if is_chilled else "false",
            "true" if is_frozen else "false",
            random.choice(suppliers)[0],
            round(random.uniform(0.15, 3.0), 3),  # weight_kg
            random.randint(50, 400),              # buffer_stock_units
        ])
        pid += 1
write_csv("products",
    ["product_id","sku","name","category","storage_type",
     "unit_cost","unit_price","tax_rate","is_chilled","is_frozen",
     "supplier_id","weight_kg","buffer_stock"],
    products)


# ---------------------------------------------------------------------------
# 6. 门店库存快照
# ---------------------------------------------------------------------------

print("Store stock snapshot...")
stock_rows = []
for s in stores:
    store_id = s[0]
    for p in products:
        product_id = p[0]
        buffer = int(p[12])
        qty = max(0, int(random.gauss(buffer * 1.5, buffer * 0.5)))
        stock_rows.append([
            store_id, product_id, qty, buffer,
            (DEFAULT_ANCHOR - timedelta(days=random.randint(0, 7))).isoformat(),
        ])
write_csv("store_stock",
    ["store_id","product_id","qty_on_hand","reorder_point","last_restocked_date"],
    stock_rows)


# ---------------------------------------------------------------------------
# 7. 供应商到仓入库
# ---------------------------------------------------------------------------

print("Inwards goods...")
START_DATE = date(2026, 1, 1)
END_DATE   = date(2026, 5, 21)
inwards = []
iid = 1
for w in warehouses:
    wh_id = w[0]
    for d in date_range(START_DATE, END_DATE):
        # 每仓每天 6–18 条入库记录
        for _ in range(random.randint(6, 18)):
            p = random.choice(products)
            qty = random.randint(40, 800)
            unit_cost = float(p[5]) * random.uniform(0.95, 1.05)
            inwards.append([
                f"IN-{iid:07d}", wh_id, p[10], p[0], qty,
                round(unit_cost, 2), d.isoformat(),
            ])
            iid += 1
write_csv("inwards_goods",
    ["receipt_id","warehouse_id","supplier_id","product_id","qty_in","unit_cost","receipt_date"],
    inwards)


# ---------------------------------------------------------------------------
# 8. 仓库到门店的发运单头与明细
# ---------------------------------------------------------------------------

print("Outbound shipments...")
# 配送码到门店映射
stores_by_region: dict[str, list[str]] = {}
for s in stores:
    stores_by_region.setdefault(s[4], []).append(s[0])

shipments = []
shipment_lines = []
shp_id = 1
for w in warehouses:
    wh_id, _, region = w[0], w[1], w[2]
    target_stores = stores_by_region.get(region, [])
    if not target_stores:
        continue
    for d in date_range(START_DATE, END_DATE):
        for store_id in target_stores:
            # 每店每天 1–3 次发运
            for _ in range(random.randint(1, 3)):
                sid_str = f"SHP-{shp_id:07d}"
                line_count = random.randint(8, 30)
                total_w = 0.0
                for p in random.sample(products, line_count):
                    qty = random.randint(5, 80)
                    weight = qty * float(p[11])
                    total_w += weight
                    shipment_lines.append([sid_str, p[0], qty, round(weight, 2)])
                shipments.append([
                    sid_str, wh_id, store_id, d.isoformat(),
                    round(total_w, 2), random.choice(["Standard","Express","Refrigerated"]),
                ])
                shp_id += 1
write_csv("shipments",
    ["shipment_id","warehouse_id","store_id","ship_date","total_weight_kg","service_level"],
    shipments)
write_csv("shipment_lines",
    ["shipment_id","product_id","qty","line_weight_kg"],
    shipment_lines)


# ---------------------------------------------------------------------------
# 9. 叉车与拣货事件
# ---------------------------------------------------------------------------

print("Forklifts...")
forklifts = []
fk_lookup_by_wh: dict[str, list[str]] = {}
fk_id = 1
for w in warehouses:
    wh_id = w[0]
    for _ in range(random.randint(8, 16)):
        fkid = f"FK-{fk_id:04d}"
        forklifts.append([
            fkid, wh_id,
            random.choice(["Toyota 8FBE","Crown ESR","Hyster H50","Linde E20","Yale ERP"]),
            random.choice([1500, 2000, 2500, 3000]),    # capacity_kg
            (DEFAULT_ANCHOR - timedelta(days=random.randint(10, 365))).isoformat(),
            random.choice(["Available","In Use","Service"]),
        ])
        fk_lookup_by_wh.setdefault(wh_id, []).append(fkid)
        fk_id += 1
write_csv("forklifts",
    ["forklift_id","warehouse_id","model","capacity_kg","last_service_date","status"],
    forklifts)

print("Pick events...")
picks = []
pk_id = 1
priority_customers = [f"STR-{i:04d}" for i in range(1, 9)]  # 前8家门店作为优先配送对象
for w in warehouses:
    wh_id = w[0]
    workers = [f"EMP-W{wh_id[-2:]}-{i:03d}" for i in range(1, 26)]
    for d in date_range(START_DATE, END_DATE):
        for _ in range(random.randint(120, 220)):
            worker = random.choice(workers)
            items = random.randint(15, 90)
            errors = max(0, int(random.gauss(0.6, 1.2)))
            duration = round(items * random.uniform(0.4, 1.1), 1)  # 分钟
            pick_rate = round(items / max(duration/60, 0.01), 1)   # 件/小时
            tare = random.choice([20, 25, 30])
            destination = random.choice([s[0] for s in stores])
            picks.append([
                f"PK-{pk_id:08d}", wh_id, worker, d.isoformat(),
                items, errors, duration, pick_rate,
                "true" if destination in priority_customers else "false",
                destination, tare,
                round(random.uniform(50, 950), 2),       # bulk_replacement_minutes
            ])
            pk_id += 1
write_csv("pick_events",
    ["pick_id","warehouse_id","worker_employee_id","pick_date",
     "items_picked","errors","duration_minutes","pick_rate_items_per_hour",
     "is_priority_customer","destination_store_id","tare_weight_kg","bulk_replacement_minutes"],
    picks)


# ---------------------------------------------------------------------------
# 10. 车辆、司机、路线与历史行程
# ---------------------------------------------------------------------------

print("Trucks...")
trucks = []
truck_lookup = []
truck_id = 1
for w in warehouses:
    wh_id = w[0]
    for _ in range(random.randint(6, 12)):
        tid = f"TRK-{truck_id:04d}"
        capacity = random.choice([12000, 18000, 22000, 26000])
        tare = capacity // 3
        trucks.append([
            tid, f"SIM-{w[2]}-{random.randint(10000,99999)}",
            random.choice(["Volvo FH","Kenworth K200","Scania R450","Isuzu Giga","Mercedes Actros"]),
            capacity, tare, wh_id,
            random.choice(["Refrigerated","Ambient","Multi-temp"]),
            random.choice(["Active","Service","Active","Active"]),
        ])
        truck_lookup.append((tid, wh_id))
        truck_id += 1
write_csv("trucks",
    ["truck_id","rego","model","capacity_kg","tare_weight_kg",
     "home_warehouse_id","temperature_zone","status"],
    trucks)

print("Drivers...")
drivers = []
drv_id = 1
for _ in range(80):
    did = f"DRV-{drv_id:04d}"
    drivers.append([
        did, f"EMP-D{drv_id:04d}",
        f"{random.choice(LAST_NAMES)}{random.choice(FIRST_NAMES)}",
        random.choice(["SIM-COLD","SIM-HEAVY"]),  # 合成教学标签，不声称运输资质
        (date(2010,1,1) + timedelta(days=random.randint(0, 5000))).isoformat(),
        random.choice([w[0] for w in warehouses]),
        random.choice(["Day","Night","Rotating"]),
    ])
    drv_id += 1
write_csv("drivers",
    ["driver_id","employee_id","name","license_class",
     "license_issued","home_warehouse_id","shift"],
    drivers)

print("Routes...")
routes = []
route_id = 1
wh_coords = {w[0]: (float(w[5]), float(w[6])) for w in warehouses}
store_coords = {s[0]: (float(s[7]), float(s[8])) for s in stores}

def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return 2 * R * math.asin(math.sqrt(a))

for w in warehouses:
    wh_id, wh_region = w[0], w[2]
    for store_id in stores_by_region.get(wh_region, []):
        lat1, lon1 = wh_coords[wh_id]
        lat2, lon2 = store_coords[store_id]
        dist = round(haversine(lat1, lon1, lat2, lon2) * random.uniform(1.15, 1.4), 1)
        dur  = round(dist / random.uniform(45, 65), 2)
        routes.append([
            f"RT-{route_id:04d}", wh_id, store_id, dist, dur,
            random.choice(["Direct","Multi-stop","Express"]),
        ])
        route_id += 1
write_csv("routes",
    ["route_id","origin_warehouse_id","destination_store_id",
     "distance_km","estimated_duration_hours","route_type"],
    routes)

print("Trips...")
trips = []
trip_id = 1
for d in date_range(START_DATE, END_DATE):
    for r in routes:
        # 每条路线每天 1–3 次行程
        for _ in range(random.randint(1, 3)):
            truck = random.choice([t[0] for t in trucks if t[5] == r[1]])
            driver = random.choice([dr[0] for dr in drivers if dr[5] == r[1]] or [drivers[0][0]])
            dep_h = random.randint(4, 18)
            dep = datetime.combine(d, time(dep_h, random.randint(0, 59)), tzinfo=timezone.utc)
            actual_dur = float(r[4]) * random.uniform(0.9, 1.3)
            arr = dep + timedelta(hours=actual_dur)
            trips.append([
                f"TR-{trip_id:07d}", truck, driver, r[0],
                dep.isoformat(timespec="minutes"),
                arr.isoformat(timespec="minutes"),
                round(actual_dur, 2),
                random.choice(["Completed","Completed","Completed","Delayed","Cancelled"]),
                round(random.uniform(2000, 25000), 1),    # cargo_weight_kg
                round(random.uniform(15, 45), 2),         # fuel_litres_per_100km
            ])
            trip_id += 1
write_csv("trips",
    ["trip_id","truck_id","driver_id","route_id",
     "departure_time","arrival_time","actual_duration_hours",
     "status","cargo_weight_kg","fuel_l_per_100km"],
    trips)


# ---------------------------------------------------------------------------
# 11. 销售单头与明细
# ---------------------------------------------------------------------------

print("Customers (loyalty)...")
customers = []
for i in range(1, 2001):
    region = random.choice(CAPITALS)[1]
    customers.append([
        f"CUS-{i:05d}",
        f"{random.choice(LAST_NAMES)}{random.choice(FIRST_NAMES)}",
        f"customer{i}@example.com",
        (date(1950, 1, 1) + timedelta(days=random.randint(0, 25000))).isoformat(),
        random.choice(["Female","Male","Non-binary","Prefer not to say"]),
        f"{random.randint(100000,899999)}",
        region,
        (date(2018,1,1) + timedelta(days=random.randint(0, 2900))).isoformat(),
        random.choice(["Bronze","Bronze","Silver","Silver","Gold","Platinum"]),
        random.choice(["Email","SMS","App","None"]),
    ])
write_csv("customers",
    ["customer_id","name","email","date_of_birth","gender",
     "postcode","province","joined_date","loyalty_tier","preferred_channel"],
    customers)

print("Sales (this may take a moment)...")
sales = []
sale_lines = []
sale_id = 1
salespeople_by_store = {s[0]: [f"EMP-S{s[0][-4:]}-{i:02d}" for i in range(1, 9)] for s in stores}

# 控制教学文件大小：默认销售窗口为 2026-04-01 到 2026-05-21
SALES_START = date(2026, 4, 1)
for d in date_range(SALES_START, END_DATE):
    weekday_mult = 1.3 if d.weekday() >= 5 else 1.0
    for s in stores:
        store_id = s[0]
        n_sales = int(random.randint(40, 120) * weekday_mult)
        for _ in range(n_sales):
            cust = random.choice(customers)[0] if random.random() < 0.65 else ""
            sp   = random.choice(salespeople_by_store[store_id])
            sale_time = time(random.randint(7, 21), random.randint(0, 59))
            n_lines = random.randint(1, 12)
            subtotal = 0.0
            tax_total = 0.0
            for p in random.sample(products, n_lines):
                qty = random.randint(1, 5)
                unit_price = float(p[6])
                tax_rate = float(p[7])
                unit_cost = float(p[5])
                line_total = qty * unit_price
                line_tax   = round(line_total * tax_rate, 2)
                profit     = round(qty * (unit_price - unit_cost), 2)
                subtotal  += line_total
                tax_total += line_tax
                sale_lines.append([
                    f"SL-{sale_id:08d}", p[0], qty, unit_price,
                    tax_rate, round(line_total, 2), line_tax, profit,
                ])
            sales.append([
                f"SL-{sale_id:08d}", store_id, d.isoformat(),
                sale_time.isoformat(timespec="seconds"),
                cust, sp, round(subtotal, 2), round(tax_total, 2),
                round(subtotal + tax_total, 2),
                random.choice(["Card","Card","Card","Cash","App"]),
            ])
            sale_id += 1
write_csv("sales",
    ["sale_id","store_id","sale_date","sale_time","customer_id",
     "salesperson_employee_id","subtotal","tax_total","total","payment_method"],
    sales)
write_csv("sale_lines",
    ["sale_id","product_id","qty","unit_price","tax_rate","line_total","line_tax","profit"],
    sale_lines)


# ---------------------------------------------------------------------------
# 12. 人力资源
# ---------------------------------------------------------------------------

print("Employees...")
DEPARTMENTS = ["Stores","Sales","Distribution","Fleet Management","Marketing","HR","IT"]
ROLES = {
    "Stores":           ["Store Manager","Assistant Manager","Department Lead","Checkout Operator","Stocker","Baker","Butcher"],
    "Sales":            ["Sales Associate","Promotions Lead","Customer Service"],
    "Distribution":     ["Warehouse Manager","Picker","Packer","Forklift Operator","Inventory Analyst"],
    "Fleet Management": ["Fleet Manager","Driver","Mechanic","Route Planner"],
    "Marketing":        ["CMO","Campaign Manager","Digital Analyst","Designer"],
    "HR":               ["CHRO","HR Business Partner","Recruiter","Payroll"],
    "IT":               ["CIO","Solution Architect","Data Engineer","Support Engineer","Security Analyst"],
}
EMPLOYMENT_TYPES = ["Full-Time","Part-Time","Casual"]

employees = []
emp_id = 1
# 上海总部：市场、人力与 IT
ho_store_id = next(s[0] for s in stores if s[3] == "上海")
for dept in ["Marketing","HR","IT"]:
    for role in ROLES[dept]:
        for _ in range(random.randint(3, 10)):
            employees.append([
                f"EMP-{emp_id:05d}",
                f"{random.choice(LAST_NAMES)}{random.choice(FIRST_NAMES)}",
                role, dept, "HEAD-OFFICE", "Head Office",
                random.choice(EMPLOYMENT_TYPES),
                (date(2012,1,1) + timedelta(days=random.randint(0, 5000))).isoformat(),
                random.randint(55000, 220000),
                "" if role.startswith(("C","CHRO","CIO","CMO")) else f"EMP-{random.randint(1, max(1, emp_id-1)):05d}",
            ])
            emp_id += 1
# 门店员工
for s in stores:
    for role in ROLES["Stores"]:
        for _ in range(random.randint(1, 6)):
            employees.append([
                f"EMP-{emp_id:05d}",
                f"{random.choice(LAST_NAMES)}{random.choice(FIRST_NAMES)}",
                role, "Stores", s[0], "Store",
                random.choice(EMPLOYMENT_TYPES),
                (date(2015,1,1) + timedelta(days=random.randint(0, 4000))).isoformat(),
                random.randint(45000, 130000),
                f"EMP-{random.randint(1, max(1, emp_id-1)):05d}",
            ])
            emp_id += 1
    for role in ROLES["Sales"]:
        for _ in range(random.randint(1, 4)):
            employees.append([
                f"EMP-{emp_id:05d}",
                f"{random.choice(LAST_NAMES)}{random.choice(FIRST_NAMES)}",
                role, "Sales", s[0], "Store",
                random.choice(EMPLOYMENT_TYPES),
                (date(2015,1,1) + timedelta(days=random.randint(0, 4000))).isoformat(),
                random.randint(48000, 95000),
                f"EMP-{random.randint(1, max(1, emp_id-1)):05d}",
            ])
            emp_id += 1
# 仓库员工
for w in warehouses:
    for role in ROLES["Distribution"]:
        for _ in range(random.randint(2, 8)):
            employees.append([
                f"EMP-{emp_id:05d}",
                f"{random.choice(LAST_NAMES)}{random.choice(FIRST_NAMES)}",
                role, "Distribution", w[0], "Warehouse",
                random.choice(EMPLOYMENT_TYPES),
                (date(2014,1,1) + timedelta(days=random.randint(0, 4500))).isoformat(),
                random.randint(55000, 140000),
                f"EMP-{random.randint(1, max(1, emp_id-1)):05d}",
            ])
            emp_id += 1
    for role in ROLES["Fleet Management"]:
        for _ in range(random.randint(2, 6)):
            employees.append([
                f"EMP-{emp_id:05d}",
                f"{random.choice(LAST_NAMES)}{random.choice(FIRST_NAMES)}",
                role, "Fleet Management", w[0], "Warehouse",
                random.choice(EMPLOYMENT_TYPES),
                (date(2014,1,1) + timedelta(days=random.randint(0, 4500))).isoformat(),
                random.randint(60000, 145000),
                f"EMP-{random.randint(1, max(1, emp_id-1)):05d}",
            ])
            emp_id += 1
for driver in drivers:
    employee_id = f"EMP-{emp_id:05d}"
    employees.append([
        employee_id, driver[2], "Driver", "Fleet Management", driver[5], "Warehouse",
        "Full-Time", date(2020, 1, 1).isoformat(), random.randint(90000, 180000), "",
    ])
    driver[1] = employee_id
    emp_id += 1

# 实际员工维度生成后统一回填外键，不保留不在维度中的占位键。
for index, employee in enumerate(employees):
    employee[9] = "" if index == 0 else employees[0][0]
for store in stores:
    store[11] = next(e[0] for e in employees if e[4] == store[0] and e[2] == "Store Manager")
for warehouse in warehouses:
    warehouse[9] = next(e[0] for e in employees if e[4] == warehouse[0] and e[2] == "Warehouse Manager")
sales_staff = {s[0]: [e[0] for e in employees if e[4] == s[0] and e[3] == "Sales"] for s in stores}
pick_staff = {w[0]: [e[0] for e in employees if e[4] == w[0] and e[2] == "Picker"] for w in warehouses}
for row in sales:
    row[5] = random.choice(sales_staff[row[1]])
for row in picks:
    row[2] = random.choice(pick_staff[row[1]])
write_csv("stores", ["store_id","name","site_name","city","province","address","postcode",
                    "latitude","longitude","size_sqm","opened_date","manager_employee_id"], stores)
write_csv("warehouses", ["warehouse_id","name","province","address","city","latitude","longitude",
                        "size_sqm","warehouse_type","manager_employee_id"], warehouses)
write_csv("drivers", ["driver_id","employee_id","name","license_class","license_issued",
                     "home_warehouse_id","shift"], drivers)
write_csv("sales", ["sale_id","store_id","sale_date","sale_time","customer_id","salesperson_employee_id",
                   "subtotal","tax_total","total","payment_method"], sales)
write_csv("pick_events", ["pick_id","warehouse_id","worker_employee_id","pick_date","items_picked",
                         "errors","duration_minutes","pick_rate_items_per_hour","is_priority_customer",
                         "destination_store_id","tare_weight_kg","bulk_replacement_minutes"], picks)
write_csv("employees",
    ["employee_id","name","role","department","location_id","location_type",
     "employment_type","hire_date","base_salary_cny","manager_employee_id"],
    employees)

print("Skills...")
SKILLS = ["模拟叉车培训","模拟重型运输培训","模拟冷链运输培训","食品安全",
         "急救","冷链操作","教学合规培训","库存管理","Power BI","Excel Advanced",
         "Cash Handling","Dangerous Goods","Customer Service","Coaching"]
skill_rows = []
sk_id = 1
for e in employees:
    n_skills = random.randint(1, 4)
    for sk in random.sample(SKILLS, n_skills):
        issued = date(2020,1,1) + timedelta(days=random.randint(0, 2000))
        skill_rows.append([
            f"SK-{sk_id:06d}", e[0], sk, issued.isoformat(),
            (issued + timedelta(days=random.choice([365, 730, 1095]))).isoformat(),
        ])
        sk_id += 1
write_csv("employee_skills",
    ["skill_record_id","employee_id","skill_name","certified_date","expiry_date"],
    skill_rows)

print("Performance KPIs...")
kpi_rows = []
for e in employees:
    for month_offset in range(6):
        month_index = args.anchor_date.year * 12 + args.anchor_date.month - 1 - 5 + month_offset
        period = f"{month_index // 12:04d}-{month_index % 12 + 1:02d}"
        kpi_rows.append([
            e[0], period,
            round(max(0, min(100, random.gauss(78, 12))), 1),
            random.randint(0, 4),
            "true" if random.random() < 0.04 else "false",
        ])
write_csv("performance_kpis",
    ["employee_id","period_yyyymm","kpi_score","absenteeism_days","turnover_flag"],
    kpi_rows)

print("Training requirements...")
COURSES = ["Cold Chain 101","Forklift Refresher","Workplace Safety","Cyber Awareness",
           "Fabric for Analysts","Customer Empathy","Leadership Essentials","First Aid Refresher"]
training_rows = []
tr_id = 1
for e in employees:
    n_courses = random.randint(1, 3)
    for course in random.sample(COURSES, n_courses):
        completion = (date(2024,1,1) + timedelta(days=random.randint(0, 800)))
        training_rows.append([
            f"TR-{tr_id:06d}", e[0], course,
            completion.isoformat(),
            random.choice(["Mandatory","Recommended","Optional"]),
            random.choice(["Completed","In Progress","Overdue"]),
        ])
        tr_id += 1
write_csv("training_records",
    ["training_id","employee_id","course_name","completion_date","priority","status"],
    training_rows)


# ---------------------------------------------------------------------------
# 13. 会员营销
# ---------------------------------------------------------------------------

print("Campaigns...")
CHANNELS = ["Email","Social","TV","Radio","In-Store","App Push","Loyalty"]
SEGMENTS = ["Families","Singles","Seniors","Students","Foodies","Health-Conscious","Budget"]
campaigns = []
for i in range(1, 41):
    start = date(2025,6,1) + timedelta(days=random.randint(0, 320))
    end = start + timedelta(days=random.randint(7, 60))
    campaigns.append([
        f"CMP-{i:03d}",
        f"{random.choice(['澄川会员日','家庭囤货','鲜食周','夏日清凉','健康生活'])}{random.choice(['优选','特惠','回馈','组合'])}",
        random.choice(CHANNELS),
        start.isoformat(), end.isoformat(),
        random.randint(20000, 1500000),
        random.choice(SEGMENTS),
        random.choice(["Active","Planned","Completed","Paused"]),
    ])
write_csv("campaigns",
    ["campaign_id","name","channel","start_date","end_date",
     "budget_cny","target_segment","status"],
    campaigns)

print("Campaign performance...")
cperf = []
for c in campaigns:
    cid = c[0]
    days_in_window = (date.fromisoformat(c[4]) - date.fromisoformat(c[3])).days + 1
    for offset in range(days_in_window):
        d = date.fromisoformat(c[3]) + timedelta(days=offset)
        impressions = random.randint(2000, 80000)
        clicks      = int(impressions * random.uniform(0.01, 0.08))
        conv        = int(clicks * random.uniform(0.02, 0.15))
        rev         = round(conv * random.uniform(25, 220), 2)
        cperf.append([cid, d.isoformat(), impressions, clicks, conv, rev])
write_csv("campaign_performance",
    ["campaign_id","date","impressions","clicks","conversions","revenue_cny"],
    cperf)


# ---------------------------------------------------------------------------
# 14. 商品促销窗口（不自动改变已生成销售价）
# ---------------------------------------------------------------------------

print("Promotions...")
promos = []
for i in range(1, 31):
    p = random.choice(products)
    start = date(2026, random.randint(1,5), random.randint(1,28))
    promos.append([
        f"PRM-{i:03d}", p[0],
        round(float(p[6]) * random.uniform(0.6, 0.9), 2),
        start.isoformat(),
        (start + timedelta(days=random.randint(3, 21))).isoformat(),
        random.choice(CHANNELS),
    ])
write_csv("promotions",
    ["promotion_id","product_id","promo_price","start_date","end_date","channel"],
    promos)


# ---------------------------------------------------------------------------
# 15. 门店能耗与合成电价
# ---------------------------------------------------------------------------

print("Energy consumption...")
energy_rows = []
for s in stores:
    for d in date_range(date(2026,1,1), END_DATE):
        base = s[9] * 0.18  # 面积乘教学系数
        kwh = round(base + random.uniform(-50, 50), 2)
        energy_rows.append([s[0], d.isoformat(), kwh, round(kwh * 0.85, 2)])
write_csv("energy_consumption",
    ["store_id","date","kwh","cost_cny"],
    energy_rows)


# ---------------------------------------------------------------------------
# 16. 损耗；不与遥测异常构建因果关系
# ---------------------------------------------------------------------------

print("Wastage...")
waste_rows = []
wid = 1
for s in stores:
    for d in date_range(date(2026,4,1), END_DATE):
        for _ in range(random.randint(2, 8)):
            p = random.choice(products)
            qty = random.randint(1, 12)
            waste_rows.append([
                f"WST-{wid:07d}", s[0], p[0], d.isoformat(), qty,
                round(qty * float(p[5]), 2),
                random.choice(["Expired","Damaged","Temperature Excursion","Overstock"]),
            ])
            wid += 1
write_csv("wastage",
    ["wastage_id","store_id","product_id","date","qty","cost_cny","reason"],
    waste_rows)


from telemetry import write_static_samples

write_static_samples(args.output_root, args.seed, args.anchor_date)
print("\n生成完成，输出目录:", args.output_root)
