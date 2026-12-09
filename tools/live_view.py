"""Live sensor view in the terminal: polls the dashboard API like the web page does."""
import json
import sys
import time
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5080"
SECONDS = int(sys.argv[2]) if len(sys.argv) > 2 else 15


def get(path):
    with urllib.request.urlopen(URL + path, timeout=3) as r:
        return json.load(r)


end = time.time() + SECONDS
first = True
while time.time() < end:
    status = get("/api/status")
    sensors = get("/api/sensors").get("sensors", {})
    lines = [f"MQTT: {status['mqtt']['state']} ({status['mqtt']['broker']})   "
             f"received={status['messages']['received']}  invalid={status['messages']['invalid']}",
             "-" * 72]
    items = sensors.items() if isinstance(sensors, dict) else [(s.get("name"), s) for s in sensors]
    for name, s in items:
        data = s.get("values") or {}
        units = s.get("units") or {}
        if isinstance(data, dict):
            vals = "  ".join(f"{k}={v}{units.get(k, '')}" for k, v in data.items())
        else:
            vals = str(data)
        lines.append(f"{str(name):<10} {vals[:60]}")
    lines.append(f"(обновление каждую секунду, осталось {int(end - time.time())} c)")
    if not first:
        sys.stdout.write(f"\x1b[{len(lines)}A")
    for ln in lines:
        sys.stdout.write("\x1b[2K" + ln + "\n")
    sys.stdout.flush()
    first = False
    time.sleep(1)
