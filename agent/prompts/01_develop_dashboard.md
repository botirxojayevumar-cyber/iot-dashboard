Develop a Python web dashboard (Flask + paho-mqtt 2.x) for the Arduino UNO R4 WiFi.

Requirements:
1. Connect to the MQTT broker 192.168.232.253:1883 (configurable with MQTT_HOST / MQTT_PORT).
2. Subscribe to arduino/thermo, arduino/distance, arduino/knob, arduino/movement, arduino/buttons
   (subscribe inside on_connect so subscriptions survive reconnects).
3. Parse payloads (JSON objects, plain numbers, key=value text) into {field: value} dicts.
4. Store the latest value and a bounded history per sensor in a thread-safe store (threading.Lock).
5. Flask routes: "/" (HTML dashboard), "/health", "/api/status", "/api/sensors",
   "/api/sensors/<name>", "/api/history/<name>" (JSON).
6. The page updates every second with fetch() without reloading and shows the MQTT
   connection status, values with units, small charts, and "waiting for data" when empty.
7. Malformed messages and unsupported topics are counted and logged, never crash the app.
8. Automatic reconnect with back-off (connect_async + loop_start + reconnect_delay_set).
9. Unit tests with pytest that need neither the broker nor the Arduino.
