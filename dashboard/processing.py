"""Conversion of raw MQTT payloads into sensor readings.

The parser is deliberately tolerant, because the exact Arduino payload
format must be confirmed in Task 1. Supported formats:

* JSON object          {"temperature": 23.5, "humidity": 41}
* nested JSON object   {"accel": {"x": 0.01, "y": 0.0, "z": 1.0}} -> accel.x, ...
* JSON scalar          23.5  /  true
* plain number         "23.5"
* key/value text       "temperature=23.5;humidity=41"  or  "x:0.1,y:0.2"

Anything else raises MalformedPayloadError; a topic outside the configured
list raises UnsupportedTopicError. Neither exception is allowed to reach the
MQTT network thread (see mqtt_client.py).
"""
import json
import math
import re

from . import config


class PayloadError(ValueError):
    """Base class for payload problems."""


class MalformedPayloadError(PayloadError):
    """The payload cannot be decoded into sensor values."""


class UnsupportedTopicError(PayloadError):
    """The message arrived on a topic the dashboard does not know."""


MAX_PAYLOAD_BYTES = 4096
_PAIR_SPLIT = re.compile(r"[,;&\s]+")
_PAIR = re.compile(r"^\s*([A-Za-z_][\w.\-]*)\s*[:=]\s*(.+?)\s*$")


def topic_to_sensor(topic, topics=None):
    """Return the sensor name for *topic* or raise UnsupportedTopicError."""
    topics = config.TOPICS if topics is None else topics
    if topic not in topics:
        raise UnsupportedTopicError(f"unsupported topic: {topic!r}")
    return topics[topic]


def _convert_scalar(value):
    """Return a JSON-friendly scalar or raise MalformedPayloadError."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise MalformedPayloadError("non-finite number in payload")
        return value
    if isinstance(value, str):
        text = value.strip()
        lowered = text.lower()
        if lowered in ("true", "on", "pressed"):
            return True
        if lowered in ("false", "off", "released"):
            return False
        try:
            number = float(text)
        except ValueError:
            return text[:100]
        if not math.isfinite(number):
            raise MalformedPayloadError("non-finite number in payload")
        return int(number) if number.is_integer() and "." not in text else number
    raise MalformedPayloadError(f"unsupported value type: {type(value).__name__}")


def _flatten(obj, prefix=""):
    values = {}
    for key, value in obj.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            values.update(_flatten(value, prefix=f"{name}."))
        elif isinstance(value, list):
            for index, item in enumerate(value):
                if isinstance(item, (dict, list)):
                    raise MalformedPayloadError("nested lists are not supported")
                values[f"{name}.{index}"] = _convert_scalar(item)
        else:
            values[name] = _convert_scalar(value)
    return values


def _parse_pairs(text):
    values = {}
    for part in _PAIR_SPLIT.split(text.strip()):
        if not part:
            continue
        match = _PAIR.match(part)
        if not match:
            return None
        values[match.group(1)] = _convert_scalar(match.group(2))
    return values or None


def parse_payload(payload):
    """Decode *payload* (bytes or str) into a flat ``{field: value}`` dict."""
    if payload is None:
        raise MalformedPayloadError("empty payload")
    if isinstance(payload, (bytes, bytearray)):
        if len(payload) > MAX_PAYLOAD_BYTES:
            raise MalformedPayloadError("payload too large")
        try:
            text = bytes(payload).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise MalformedPayloadError("payload is not valid UTF-8") from exc
    elif isinstance(payload, str):
        text = payload
    else:
        raise MalformedPayloadError(f"unsupported payload type: {type(payload).__name__}")

    text = text.strip().strip("\x00")
    if not text:
        raise MalformedPayloadError("empty payload")

    try:
        data = json.loads(text)
    except (json.JSONDecodeError, RecursionError):
        data = None
        decoded = False
    else:
        decoded = True

    if decoded:
        if isinstance(data, dict):
            if not data:
                raise MalformedPayloadError("empty JSON object")
            return _flatten(data)
        if isinstance(data, list):
            raise MalformedPayloadError("JSON arrays are not supported")
        if data is None:
            raise MalformedPayloadError("null payload")
        return {"value": _convert_scalar(data)}

    pairs = _parse_pairs(text)
    if pairs is not None:
        return pairs

    scalar = _convert_scalar(text)
    if isinstance(scalar, (int, float)):
        return {"value": scalar}
    raise MalformedPayloadError(f"cannot parse payload: {text[:60]!r}")


def process_message(topic, payload, topics=None):
    """Validate topic and payload; return ``(sensor_name, values)``."""
    sensor = topic_to_sensor(topic, topics)
    return sensor, parse_payload(payload)


def unit_for(field):
    """Return the measurement unit for a field name ('' if unknown)."""
    leaf = field.rsplit(".", 1)[-1].lower()
    return config.FIELD_UNITS.get(field.lower(), config.FIELD_UNITS.get(leaf, ""))
