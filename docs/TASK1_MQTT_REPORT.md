# Task 1 — MQTT data investigation report

> **IMPORTANT:** this file is a template. The broker `192.168.232.253` is on the
> university's local network, so the real data must be collected in the lab:
>
> ```bash
> python tools/mqtt_investigate.py --host 192.168.232.253 --seconds 60 --all
> ```
>
> The script overwrites this file with a table for every topic (format, example payload,
> fields, types, min/max, frequency). Alternative with Mosquitto tools:
> `mosquitto_sub -h 192.168.232.253 -p 1883 -t 'arduino/#' -v`

## Expected structure (Arduino Plug and Make Kit, Modulino sensors)

| Topic | Sensor | Expected fields | Type | Unit |
|---|---|---|---|---|
| `arduino/thermo` | Modulino Thermo (HS300x) | `temperature`, `humidity` | float | °C, %RH |
| `arduino/distance` | Modulino Distance (VL53L4CD ToF) | `distance` | int/float | mm |
| `arduino/knob` | Modulino Knob (rotary encoder) | `position` (steps), `pressed` | int, bool | steps |
| `arduino/movement` | Modulino Movement (LSM6DSOX IMU) | `x`, `y`, `z` (accel.), optionally `gx`,`gy`,`gz` | float | g, °/s |
| `arduino/buttons` | Modulino Buttons | `a`, `b`, `c` | bool / 0-1 | — |

The dashboard does not depend on these exact field names: any JSON object, plain number
or `key=value` text is parsed and displayed. After the real investigation, only the
units table `FIELD_UNITS` in `dashboard/config.py` may need to be updated.

## Result of the test run with the simulator (`tools/simulator.py`)

| Topic | Format | Example payload |
|---|---|---|
| `arduino/thermo` | JSON object | `{"temperature": 23.51, "humidity": 49.8}` |
| `arduino/distance` | JSON object | `{"distance": 477}` |
| `arduino/knob` | JSON object | `{"position": 1, "pressed": true}` |
| `arduino/movement` | JSON object | `{"x": 0.031, "y": 0.029, "z": 1.014}` |
| `arduino/buttons` | JSON object | `{"a": true, "b": false, "c": false}` |
