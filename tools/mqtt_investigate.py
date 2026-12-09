"""Task 1 — MQTT data investigation.

Subscribes to the five Arduino topics for a while, prints every message and
writes a Markdown report describing the payload structure, data types and
value ranges of every field.

    python tools/mqtt_investigate.py --host 192.168.232.253 --seconds 60
    python tools/mqtt_investigate.py --all     # subscribe to arduino/# too
"""
import argparse
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime

import paho.mqtt.client as mqtt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dashboard.processing import PayloadError, parse_payload, unit_for  # noqa: E402

TOPICS = ["arduino/thermo", "arduino/distance", "arduino/knob",
          "arduino/movement", "arduino/buttons"]


def detect_format(raw):
    text = raw.decode("utf-8", errors="replace").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return "text (key=value)" if ("=" in text or ":" in text) else "plain text"
    return f"JSON {type(data).__name__}"


class Investigation:
    def __init__(self):
        self.messages = defaultdict(list)      # topic -> [(time, raw)]
        self.fields = defaultdict(lambda: defaultdict(list))  # topic -> field -> values
        self.errors = defaultdict(list)

    def on_message(self, client, userdata, msg):
        now = time.time()
        self.messages[msg.topic].append((now, msg.payload))
        print(f"{datetime.now():%H:%M:%S.%f}"[:-3], msg.topic, msg.payload.decode("utf-8", "replace"))
        try:
            for field, value in parse_payload(msg.payload).items():
                self.fields[msg.topic][field].append(value)
        except PayloadError as exc:
            self.errors[msg.topic].append(str(exc))

    def report(self, host, port, seconds):
        lines = [
            "# Task 1 — MQTT data investigation report", "",
            f"* Broker: `{host}:{port}`",
            f"* Date: {datetime.now():%Y-%m-%d %H:%M}",
            f"* Observation time: {seconds} s", "",
        ]
        topics = TOPICS + sorted(t for t in self.messages if t not in TOPICS)
        for topic in topics:
            msgs = self.messages.get(topic, [])
            lines.append(f"## `{topic}`")
            if not msgs:
                lines += ["", "No messages received during the observation period.", ""]
                continue
            times = [t for t, _ in msgs]
            rate = (len(msgs) - 1) / (times[-1] - times[0]) if len(msgs) > 1 and times[-1] > times[0] else 0
            lines += [
                "",
                f"* Messages: {len(msgs)} (≈ {rate:.2f} msg/s, period ≈ {1 / rate:.2f} s)" if rate
                else f"* Messages: {len(msgs)}",
                f"* Format: {detect_format(msgs[-1][1])}",
                f"* Example payload: `{msgs[-1][1].decode('utf-8', 'replace')}`",
            ]
            if self.errors.get(topic):
                lines.append(f"* Unparseable messages: {len(self.errors[topic])}")
            lines += ["", "| Field | Type | Min | Max | Last | Unit (assumed) |",
                      "|---|---|---|---|---|---|"]
            for field, values in self.fields[topic].items():
                types = sorted({type(v).__name__ for v in values})
                numeric = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
                lo = min(numeric) if numeric else "—"
                hi = max(numeric) if numeric else "—"
                lines.append(f"| `{field}` | {'/'.join(types)} | {lo} | {hi} | {values[-1]} | {unit_for(field) or '?'} |")
            lines.append("")
        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default=os.environ.get("MQTT_HOST", "192.168.232.253"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MQTT_PORT", "1883")))
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--all", action="store_true", help="also subscribe to arduino/#")
    parser.add_argument("--output", default="docs/TASK1_MQTT_REPORT.md")
    args = parser.parse_args()

    inv = Investigation()
    client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                         client_id=f"investigator-{os.getpid()}")
    client.on_message = inv.on_message
    subs = [(t, 0) for t in TOPICS] + ([("arduino/#", 0)] if args.all else [])
    client.on_connect = lambda c, u, f, rc, p=None: (print(f"Connected: {rc}"), c.subscribe(subs))

    client.connect(args.host, args.port, keepalive=30)
    client.loop_start()
    try:
        time.sleep(args.seconds)
    except KeyboardInterrupt:
        pass
    client.loop_stop()
    client.disconnect()

    report = inv.report(args.host, args.port, args.seconds)
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    print("\n" + report)
    print(f"\nReport saved to {args.output}")


if __name__ == "__main__":
    main()
