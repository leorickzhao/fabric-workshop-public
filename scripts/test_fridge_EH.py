"""兼容旧诊断文件名；只在显式运行且提供 --send 时才发送。"""

from telemetry import producer_main

if __name__ == "__main__":
    producer_main("fridge")
