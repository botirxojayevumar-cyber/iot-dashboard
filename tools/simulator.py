"""Arduino simulator: publishes realistic fake sensor data to an MQTT broker.

Useful for demos and development when the real Arduino is not available.

    python tools/simulator.py --host localhost
    python tools/simulator.py --host localhost --malformed   # also send bad data
"""
import argparse
import json
import math
import random
import time

import paho.mqtt.client as mqtt


def readings(t, knob):
    return {
        "arduino/thermo": {"temperature": round(23 + 1.5 * math.sin(t / 20) + random.uniform(-.1, .1), 2),
                           "humidity": round(45 + 5 * math.cos(t / 30) + random.uniform(-.5, .5), 1)},
        "arduino/distance": {"distance": int(300 + 200 * math.sin(t / 5) + random.uniform(-10, 10))},
        "arduino/knob": {"position": knob, "pressed": random.random() < .05},
        "arduino/movement": {"x": round(random.gauss(0, .03), 3), "y": round(random.gauss(0, .03), 3),
                             "z": round(1 + random.gauss(0, .02), 3)},
        "arduino/buttons": {"a": random.random() < .1, "b": random.random() < .1, "c": random.random() < .1},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--malformed", action="store_true")
    args = parser.parse_args()

    client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2, client_id="arduino-simulator")
    client.connect(args.host, args.port)
    client.loop_start()
    start, knob = time.time(), 0
    print(f"Publishing to {args.host}:{args.port} every {args.interval}s (Ctrl+C to stop)")
    try:
        while True:
            knob += random.choice([-1, 0, 0, 1])
            for topic, payload in readings(time.time() - start, knob).items():
                client.publish(topic, json.dumps(payload))
            if args.malformed and random.random() < .2:
                client.publish("arduino/thermo", b"{broken json")
                client.publish("arduino/unknown", b"42")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
