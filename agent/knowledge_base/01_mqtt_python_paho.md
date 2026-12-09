# MQTT communication in Python (paho-mqtt 2.x)

## MQTT basics
MQTT is a lightweight publish/subscribe protocol over TCP (default port 1883, 8883 for TLS).
A *broker* (e.g. Mosquitto) routes messages. *Publishers* send a payload (bytes) to a *topic*
such as `arduino/thermo`; *subscribers* receive every message on the topics they subscribed to.
Topic wildcards: `+` matches one level (`arduino/+`), `#` matches all remaining levels (`arduino/#`).
QoS 0 = at most once, QoS 1 = at least once, QoS 2 = exactly once. Retained messages are
delivered to new subscribers immediately. Keepalive: the client pings the broker; if the broker
hears nothing for 1.5 x keepalive, it drops the client.

## Creating a client (paho-mqtt 2.x)
In paho-mqtt 2.0 the callback API version must be given explicitly:

```python
import paho.mqtt.client as mqtt

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                     client_id="dashboard-1234", clean_session=True)
```

Each client id must be unique on the broker: a second client with the same id makes the
broker disconnect the first one, which produces an endless connect/disconnect loop.

## Callbacks (VERSION2 signatures)
```python
def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print("refused", reason_code); return
    client.subscribe([("arduino/thermo", 0), ("arduino/distance", 0)])

def on_disconnect(client, userdata, flags, reason_code, properties):
    print("disconnected", reason_code)

def on_message(client, userdata, msg):
    print(msg.topic, msg.payload)      # payload is bytes -> msg.payload.decode("utf-8")

client.on_connect = on_connect
client.on_disconnect = on_disconnect
client.on_message = on_message
```
Subscribe inside `on_connect`, so that subscriptions are restored after every reconnect.
Exceptions raised inside callbacks are caught by paho and logged (`suppress_exceptions`),
but you should catch them yourself so one bad message never breaks processing.

## Network loop and automatic reconnect
* `client.loop_forever()` blocks the current thread and reconnects automatically.
* `client.loop_start()` starts a background thread; `client.loop_stop()` stops it.
* `client.connect_async(host, port, keepalive)` + `loop_start()` does not block and does not
  raise if the broker is down at start-up; the loop keeps retrying.
* `client.reconnect_delay_set(min_delay=1, max_delay=30)` sets exponential back-off.

```python
client.reconnect_delay_set(1, 30)
client.connect_async("192.168.232.253", 1883, keepalive=30)
client.loop_start()
```

## Publishing
```python
info = client.publish("arduino/thermo", json.dumps({"temperature": 23.4}), qos=0, retain=False)
info.wait_for_publish()
```

## Authentication / TLS
`client.username_pw_set(user, password)`; `client.tls_set(ca_certs="ca.crt")` for port 8883.

## Command-line tools (Mosquitto)
`mosquitto_sub -h 192.168.232.253 -p 1883 -t 'arduino/#' -v` prints topic and payload.
`mosquitto_pub -h localhost -t arduino/thermo -m '{"temperature":22}'` publishes a test message.

## Arduino UNO R4 WiFi side (ArduinoMqttClient)
The Arduino typically uses `WiFiS3` + `ArduinoMqttClient`: `mqttClient.connect(broker, 1883)`,
then `mqttClient.beginMessage(topic); mqttClient.print(payload); mqttClient.endMessage();`
Modulino sensors of the Plug and Make Kit: Thermo (temperature °C, humidity %), Distance
(time-of-flight, millimetres), Knob (rotary encoder position + press), Movement (LSM6DSOX
accelerometer in g, gyroscope in °/s), Buttons (three push buttons A, B, C).
