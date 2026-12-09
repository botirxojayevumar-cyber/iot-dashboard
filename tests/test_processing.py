"""MQTT payload processing, invalid messages, unsupported topics."""
import pytest

from dashboard.processing import (
    MalformedPayloadError,
    UnsupportedTopicError,
    parse_payload,
    process_message,
    topic_to_sensor,
    unit_for,
)


@pytest.mark.parametrize("topic,sensor", [
    ("arduino/thermo", "thermo"),
    ("arduino/distance", "distance"),
    ("arduino/knob", "knob"),
    ("arduino/movement", "movement"),
    ("arduino/buttons", "buttons"),
])
def test_all_five_topics_are_supported(topic, sensor):
    assert topic_to_sensor(topic) == sensor


def test_json_object_payload():
    assert parse_payload(b'{"temperature": 23.5, "humidity": 41}') == {
        "temperature": 23.5, "humidity": 41}


def test_nested_json_is_flattened():
    values = parse_payload(b'{"accel": {"x": 0.01, "y": -0.02, "z": 0.98}, "gyro": [1, 2, 3]}')
    assert values == {"accel.x": 0.01, "accel.y": -0.02, "accel.z": 0.98,
                      "gyro.0": 1, "gyro.1": 2, "gyro.2": 3}


def test_plain_number_payload():
    assert parse_payload(b"412") == {"value": 412}
    assert parse_payload(b" 23.75\n") == {"value": 23.75}


def test_json_boolean_payload():
    assert parse_payload(b"true") == {"value": True}


def test_key_value_text_payload():
    assert parse_payload("a=1;b=0;c=1") == {"a": 1, "b": 0, "c": 1}
    assert parse_payload("x:0.1, y:-0.2, z:1.0") == {"x": 0.1, "y": -0.2, "z": 1.0}


def test_string_values_converted():
    assert parse_payload(b'{"pressed": "true", "count": "7"}') == {"pressed": True, "count": 7}


def test_process_message_returns_sensor_and_values():
    assert process_message("arduino/knob", b'{"position": 12, "pressed": false}') == (
        "knob", {"position": 12, "pressed": False})


@pytest.mark.parametrize("payload", [
    b"",
    b"   ",
    b"null",
    b"{}",
    b"[1, 2, 3]",
    b"hello world",
    b'{"temperature": ',
    b"\xff\xfe\xfa",
    b'{"t": NaN}',
    b"x" * 5000,
    None,
])
def test_malformed_payloads_rejected(payload):
    with pytest.raises(MalformedPayloadError):
        parse_payload(payload)


@pytest.mark.parametrize("topic", ["arduino/unknown", "other/thermo", "arduino/thermo/extra", ""])
def test_unsupported_topics_rejected(topic):
    with pytest.raises(UnsupportedTopicError):
        process_message(topic, b"1")


def test_units():
    assert unit_for("temperature") == "°C"
    assert unit_for("accel.x") == "g"
    assert unit_for("something_else") == ""
