"""Application configuration.

Every value can be overridden with an environment variable, so the same
Docker image works in the lab (real broker), in Jenkins and in tests.
"""
import os
import uuid

MQTT_HOST = os.environ.get("MQTT_HOST", "192.168.232.253")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USERNAME = os.environ.get("MQTT_USERNAME") or None
MQTT_PASSWORD = os.environ.get("MQTT_PASSWORD") or None
# A unique id: two clients with the same id disconnect each other on the broker.
MQTT_CLIENT_ID = os.environ.get("MQTT_CLIENT_ID") or f"iot-dashboard-{uuid.uuid4().hex[:8]}"
MQTT_KEEPALIVE = int(os.environ.get("MQTT_KEEPALIVE", "30"))
# Reconnect back-off (seconds): paho doubles the delay up to the maximum.
MQTT_RECONNECT_MIN = int(os.environ.get("MQTT_RECONNECT_MIN", "1"))
MQTT_RECONNECT_MAX = int(os.environ.get("MQTT_RECONNECT_MAX", "30"))

# The five topics published by the Arduino UNO R4 WiFi.
# Key = topic, value = short sensor name used by the API and the web page.
TOPICS = {
    "arduino/thermo": "thermo",
    "arduino/distance": "distance",
    "arduino/knob": "knob",
    "arduino/movement": "movement",
    "arduino/buttons": "buttons",
}

# Human-readable titles and measurement units for known fields.
# Fields that are not listed here are still shown, just without a unit.
# Update after Task 1 if the real payloads use different field names.
SENSOR_TITLES = {
    "thermo": "Temperature / Humidity",
    "distance": "Distance",
    "knob": "Rotary knob",
    "movement": "Movement (IMU)",
    "buttons": "Buttons",
}

FIELD_UNITS = {
    "temperature": "°C",
    "temp": "°C",
    "humidity": "%RH",
    "hum": "%RH",
    "distance": "mm",
    "distance_mm": "mm",
    "distance_cm": "cm",
    "x": "g",
    "y": "g",
    "z": "g",
    "ax": "g",
    "ay": "g",
    "az": "g",
    "gx": "°/s",
    "gy": "°/s",
    "gz": "°/s",
    "roll": "°/s",
    "pitch": "°/s",
    "yaw": "°/s",
}

# How many historical points are kept per sensor (for the charts).
HISTORY_SIZE = int(os.environ.get("HISTORY_SIZE", "120"))

# A sensor is reported as "stale" if no message arrived for this many seconds.
STALE_AFTER_SECONDS = float(os.environ.get("STALE_AFTER_SECONDS", "15"))

HTTP_HOST = os.environ.get("HTTP_HOST", "0.0.0.0")
HTTP_PORT = int(os.environ.get("HTTP_PORT", "5000"))

# Set to "0" to start the web app without an MQTT client (used in tests/CI).
MQTT_ENABLED = os.environ.get("MQTT_ENABLED", "1") != "0"
