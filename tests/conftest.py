import os
import sys

import pytest

# Tests must never try to reach the real broker.
os.environ["MQTT_ENABLED"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dashboard.mqtt_client import MqttWorker  # noqa: E402
from dashboard.store import SensorStore  # noqa: E402
from dashboard.web import create_app  # noqa: E402


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def store(clock):
    return SensorStore(clock=clock)


@pytest.fixture
def worker(store):
    return MqttWorker(store, client_factory=lambda: None)


@pytest.fixture
def app(store):
    application = create_app(store=store, start_mqtt=False)
    application.config["TESTING"] = True
    return application


@pytest.fixture
def client(app):
    return app.test_client()
