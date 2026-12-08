"""冷柜/车辆共用事件模型：默认离线、有界；模拟坐标不是道路导航。"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import signal
import sys
import threading
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from workshop_config import DEFAULT_ANCHOR, DEFAULT_SEED

ROOT = Path(__file__).resolve().parent.parent
FRIDGE_FIELDS = [
    "event_time", "store_id", "fridge_id", "unit_type",
    "temperature_c", "humidity_pct", "door_open",
]
TRUCK_FIELDS = [
    "event_time", "truck_id", "trip_id", "origin_warehouse_id", "destination_store_id",
    "latitude", "longitude", "speed_kmh", "heading_deg", "cargo_temp_c", "progress_pct",
]


def read_csv(root: Path, name: str) -> list[dict]:
    with (root / "data" / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class EventSimulator:
    def __init__(self, kind: str, root: Path = ROOT, seed: int = DEFAULT_SEED):
        if kind not in {"fridge", "truck"}:
            raise ValueError(f"Unknown telemetry kind: {kind}")
        self.kind = kind
        self.rng = random.Random(seed)
        self.sequence = 0
        self.state = {}
        self.items = read_csv(root, "fridges_freezers" if kind == "fridge" else "trucks")
        if kind == "truck":
            self.items = [t for t in self.items if t["status"] == "Active"]
            self.warehouses = {w["warehouse_id"]: w for w in read_csv(root, "warehouses")}
            self.stores = {}
            for store in read_csv(root, "stores"):
                self.stores.setdefault(store["province"], []).append(store)
        if not self.items:
            raise ValueError(f"No {kind} entities available in {root / 'data'}")

    def event(self, item: dict, when: datetime, interval: float) -> dict:
        if when.tzinfo is None or when.utcoffset() is None:
            raise ValueError("event_time must be timezone aware")
        when = when.astimezone(timezone.utc)
        if self.kind == "fridge":
            return self._fridge(item, when)
        return self._truck(item, when, interval)

    def _fridge(self, item: dict, when: datetime) -> dict:
        rng = self.rng
        low, high = float(item["min_safe_temp_c"]), float(item["max_safe_temp_c"])
        target = (low + high) / 2
        state = self.state.setdefault(item["fridge_id"], {"temp": target, "humidity": 55.0, "door": 0, "excursion": 0})
        if not state["door"] and rng.random() < 0.03:
            state["door"] = rng.randint(1, 3)
        if not state["excursion"] and rng.random() < 0.005:
            state["excursion"] = rng.randint(6, 15)
        door = state["door"] > 0
        drift = (target - state["temp"]) * 0.25 + rng.uniform(-0.4, 0.4)
        if door:
            drift += rng.uniform(1, 2.5)
        if state["excursion"]:
            drift += rng.uniform(0.6, 1.4)
        state["door"] = max(0, state["door"] - 1)
        state["excursion"] = max(0, state["excursion"] - 1)
        state["temp"] = round(state["temp"] + drift, 2)
        state["humidity"] = round(max(10, min(95, state["humidity"] + rng.uniform(-1.5, 1.5) + (8 if door else 0))), 1)
        return {
            "telemetry_type": "fridge", "event_time": when.isoformat(),
            "store_id": item["store_id"], "fridge_id": item["fridge_id"],
            "unit_type": item["unit_type"], "code_name": item["code_name"], "model": item["model"],
            "temperature_c": state["temp"], "humidity_pct": state["humidity"], "door_open": door,
            "min_safe_temp_c": low, "max_safe_temp_c": high,
        }

    def _truck(self, item: dict, when: datetime, interval: float) -> dict:
        rng = self.rng
        key = item["truck_id"]
        if key not in self.state:
            warehouse = self.warehouses[item["home_warehouse_id"]]
            destination = rng.choice(self.stores[warehouse["province"]])
            self.sequence += 1
            self.state[key] = {"origin": warehouse, "destination": destination, "progress": 0.0,
                               "trip": f"LIVE-{self.sequence:08d}", "speed": rng.uniform(35, 65)}
        state = self.state[key]
        origin, dest = state["origin"], state["destination"]
        lat1, lon1 = float(origin["latitude"]), float(origin["longitude"])
        lat2, lon2 = float(dest["latitude"]), float(dest["longitude"])
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        delta_phi, delta_lon = phi2 - phi1, math.radians(lon2 - lon1)
        arc = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lon / 2) ** 2
        distance = 6371 * 2 * math.asin(math.sqrt(min(1, arc)))
        state["progress"] = min(1, state["progress"] + state["speed"] * interval / 3600 / max(distance, 0.1))
        p = state["progress"]
        heading = math.degrees(math.atan2(math.sin(delta_lon) * math.cos(phi2),
                    math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta_lon))) % 360
        payload = {
            "telemetry_type": "truck", "event_time": when.isoformat(),
            "truck_id": key, "rego": item["rego"], "trip_id": state["trip"],
            "origin_warehouse_id": origin["warehouse_id"], "destination_store_id": dest["store_id"],
            "latitude": round(lat1 + (lat2 - lat1) * p + rng.uniform(-0.002, 0.002), 6),
            "longitude": round(lon1 + (lon2 - lon1) * p + rng.uniform(-0.002, 0.002), 6),
            "speed_kmh": 0 if p == 1 else round(state["speed"] * rng.uniform(0.85, 1.1), 1),
            "heading_deg": round(heading, 1),
            "cargo_temp_c": round((3 if item["temperature_zone"] == "Refrigerated" else 22) + rng.uniform(-1.5, 1.5), 2),
            "progress_pct": round(p * 100, 1), "status": "Arrived" if p == 1 else "In Transit",
        }
        if p == 1:
            del self.state[key]
        return payload

    def events(self, when: datetime, interval: float):
        for item in self.items:
            yield self.event(item, when, interval)


def write_static_samples(root: Path, seed: int, anchor=DEFAULT_ANCHOR):
    out = root / "telemetry"
    out.mkdir(parents=True, exist_ok=True)
    start = datetime.combine(anchor - timedelta(days=6), time(), timezone.utc)
    for kind, interval, fields in [("fridge", 300, FRIDGE_FIELDS), ("truck", 1800, TRUCK_FIELDS)]:
        simulator = EventSimulator(kind, root, seed)
        path = out / f"{kind}_telemetry_1week.csv"
        count = 0
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for seconds in range(0, 7 * 86400, interval):
                for event in simulator.events(start + timedelta(seconds=seconds), interval):
                    writer.writerow(event)
                    count += 1
        print(f"  生成 {path.name}: {count:,} 行")


def positive_int(value):
    value = int(value)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return value


def producer_main(kind: str):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="澄川遥测；默认离线且只运行一轮，--send 才实际发送。")
    parser.add_argument("--send", action="store_true", help="实际发送；需已批准的云环境/网络/RBAC")
    parser.add_argument("--cycles", type=positive_int, default=1)
    parser.add_argument("--interval-seconds", type=positive_int, default=300 if kind == "fridge" else 1800)
    parser.add_argument("--speedup", type=positive_int, default=1, help="仅加速等待，模拟业务时间跨度不变")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--data-root", type=Path, default=ROOT)
    args = parser.parse_args()
    simulator = EventSimulator(kind, args.data_root, args.seed)
    if not args.send:
        start = datetime.combine(DEFAULT_ANCHOR, time(), timezone.utc)
        for cycle in range(args.cycles):
            for event in simulator.events(start + timedelta(seconds=cycle * args.interval_seconds), args.interval_seconds):
                print(json.dumps(event, ensure_ascii=False))
        print(f"离线完成：{kind}, {len(simulator.items) * args.cycles} events; 未导入 Azure SDK/未发送。", file=sys.stderr)
        return

    from dotenv import load_dotenv
    from azure.eventhub import EventData, EventHubProducerClient
    from azure.identity import DefaultAzureCredential

    load_dotenv(Path(__file__).with_name(".env"))
    namespace = os.environ.get("EVENT_HUB_FULLY_QUALIFIED_NAMESPACE", "").strip()
    hub = os.environ.get(f"EH_NAME_{kind.upper()}", f"cc-{kind}-telemetry").strip()
    if not namespace or "<" in namespace or not namespace.endswith(".servicebus.windows.net"):
        parser.error("Set an approved global-cloud EVENT_HUB_FULLY_QUALIFIED_NAMESPACE; no placeholders.")
    if not hub:
        parser.error("Event Hub name cannot be empty.")
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    with DefaultAzureCredential() as credential:
        with EventHubProducerClient(fully_qualified_namespace=namespace, eventhub_name=hub,
                                   credential=credential, auth_timeout=30) as producer:
            for cycle in range(args.cycles):
                if stop.is_set():
                    break
                batch = producer.create_batch()
                count = 0
                for event in simulator.events(datetime.now(timezone.utc), args.interval_seconds):
                    data = EventData(json.dumps(event, ensure_ascii=False))
                    try:
                        batch.add(data)
                    except ValueError:
                        if not len(batch):
                            raise
                        producer.send_batch(batch)
                        batch = producer.create_batch()
                        batch.add(data)
                    count += 1
                if len(batch):
                    producer.send_batch(batch)
                print(f"{kind}: 已发送 {count} events; cycle {cycle + 1}/{args.cycles}")
                if cycle + 1 < args.cycles:
                    stop.wait(args.interval_seconds / args.speedup)
