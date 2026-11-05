"""冷柜遥测入口；默认只生成一轮 JSON，不连接 Azure。"""

from telemetry import producer_main

if __name__ == "__main__":
    producer_main("fridge")
