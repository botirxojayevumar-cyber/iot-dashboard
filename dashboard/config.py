ALERT_THRESHOLDS = {
    "thermo": {"temperature": {"max": 30}},
    "distance": {"distance": {"min": 100}},
}
HISTORY_SIZE = 120
TOPICS = {
    "arduino/thermo": "thermo",
    "arduino/distance": "distance",
    "arduino/knob": "knob",
    "arduino/movement": "movement",
    "arduino/buttons": "buttons",
}
