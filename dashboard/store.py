"""Thread-safe in-memory storage for the latest sensor values.

The MQTT network thread writes into the store, while Flask request threads
read from it. Every access goes through a single ``threading.Lock`` and the
readers always receive copies, so no caller can observe a half-updated state.
"""
import copy
import threading
import time
from collections import deque

from . import config


class SensorStore:
    def __init__(self, sensors=None, history_size=None, clock=time.time):
        self._lock = threading.Lock()
        self._clock = clock
        self._history_size = history_size or config.HISTORY_SIZE
        self._sensors = list(sensors if sensors is not None else config.TOPICS.values())
        self._latest = {}
        self._history = {name: deque(maxlen=self._history_size) for name in self._sensors}
        self._message_counts = {name: 0 for name in self._sensors}
        self._status = {
            "connected": False,
            "state": "disconnected",
            "broker": f"{config.MQTT_HOST}:{config.MQTT_PORT}",
            "last_change": None,
            "last_error": None,
            "reconnects": 0,
        }
        self._ever_connected = False
        self._stats = {"received": 0, "invalid": 0, "unsupported": 0, "last_invalid": None}

    # ---- sensor data -------------------------------------------------
    def update(self, sensor, values, timestamp=None):
        if sensor not in self._history:
            raise KeyError(f"unknown sensor: {sensor}")
        if not isinstance(values, dict) or not values:
            raise ValueError("values must be a non-empty dict")
        ts = self._clock() if timestamp is None else timestamp
        with self._lock:
            self._latest[sensor] = {"values": dict(values), "timestamp": ts}
            self._history[sensor].append({"t": ts, "values": dict(values)})
            self._message_counts[sensor] += 1
            self._stats["received"] += 1

    def get(self, sensor):
        with self._lock:
            entry = self._latest.get(sensor)
            return copy.deepcopy(entry) if entry else None

    def get_all(self):
        now = self._clock()
        with self._lock:
            result = {}
            for name in self._sensors:
                entry = self._latest.get(name)
                if entry is None:
                    result[name] = {"values": None, "timestamp": None, "age": None,
                                    "stale": True, "messages": 0}
                    continue
                age = max(0.0, now - entry["timestamp"])
                result[name] = {
                    "values": dict(entry["values"]),
                    "timestamp": entry["timestamp"],
                    "age": round(age, 1),
                    "stale": age > config.STALE_AFTER_SECONDS,
                    "messages": self._message_counts[name],
                }
            return result

    def history(self, sensor, limit=None):
        with self._lock:
            if sensor not in self._history:
                raise KeyError(sensor)
            points = list(self._history[sensor])
        if limit is not None:
            points = points[-limit:] if limit > 0 else []
        return copy.deepcopy(points)

    @property
    def sensors(self):
        return list(self._sensors)

    # ---- error statistics ---------------------------------------------
    def record_invalid(self, topic, reason):
        with self._lock:
            self._stats["invalid"] += 1
            self._stats["last_invalid"] = {"topic": topic, "reason": str(reason)[:200],
                                           "timestamp": self._clock()}

    def record_unsupported(self, topic):
        with self._lock:
            self._stats["unsupported"] += 1

    def stats(self):
        with self._lock:
            return copy.deepcopy(self._stats)

    # ---- connection status --------------------------------------------
    def set_status(self, state, connected, error=None, broker=None):
        with self._lock:
            if connected and not self._status["connected"]:
                if self._ever_connected:
                    self._status["reconnects"] += 1
                self._ever_connected = True
            self._status["state"] = state
            self._status["connected"] = bool(connected)
            self._status["last_change"] = self._clock()
            if broker:
                self._status["broker"] = broker
            if error is not None:
                self._status["last_error"] = str(error)

    def status(self):
        with self._lock:
            return dict(self._status)
