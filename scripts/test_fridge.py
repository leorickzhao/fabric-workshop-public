"""旧 IoT Hub 诊断入口已退出本课程；主线为 Event Hubs，不读取设备密钥。"""

if __name__ == "__main__":
    raise SystemExit("请改用 python scripts\\fridge_telemetry_producer.py；默认离线，--send 才发送。")
