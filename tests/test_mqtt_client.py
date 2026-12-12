"""MQTT callbacks tested with a fake paho client (no broker needed)."""
from types import SimpleNamespace

from dashboard.mqtt_client import MqttWorker


class FakeReason:
    def __init__(self, failure=False):
        self.is_failure = failure

    def __str__(self):
        return "Not authorized" if self.is_failure else "Success"


class FakeClient:
    def __init__(self):
        self.subscriptions = []
        self.connected_to = None
        self.loop_started = False

    def subscribe(self, topics):
        self.subscriptions.append(topics)

    def reconnect_delay_set(self, min_delay, max_delay):
        self.delays = (min_delay, max_delay)

    def connect_async(self, host, port, keepalive):
        self.connected_to = (host, port)

    def loop_start(self):
        self.loop_started = True

    def username_pw_set(self, *args):
        pass


def test_valid_message_is_stored(worker, store):
    assert worker.handle("arduino/thermo", b'{"temperature": 21.5}') is True
    assert store.get("thermo")["values"] == {"temperature": 21.5}


def test_malformed_message_is_counted_not_raised(worker, store):
    assert worker.handle("arduino/thermo", b"{broken") is False
    stats = store.stats()
    assert stats["invalid"] == 1 and stats["last_invalid"]["topic"] == "arduino/thermo"
    assert store.get("thermo") is None


def test_unsupported_topic_is_ignored(worker, store):
    assert worker.handle("arduino/pressure", b"1") is False
    assert store.stats()["unsupported"] == 1


def test_on_message_uses_paho_message_object(worker, store):
    worker.on_message(None, None, SimpleNamespace(topic="arduino/knob", payload=b"5"))
    assert store.get("knob")["values"] == {"value": 5}


def test_start_subscribes_to_all_topics_on_connect(store):
    fake = FakeClient()
    worker = MqttWorker(store, host="broker.test", port=1883, client_factory=lambda: fake).start()
    assert fake.connected_to == ("broker.test", 1883) and fake.loop_started
    assert store.status()["state"] == "connecting"

    worker.on_connect(fake, None, {}, FakeReason())
    topics = {t for t, _qos in fake.subscriptions[0]}
    assert topics == {"arduino/thermo", "arduino/distance", "arduino/knob",
                      "arduino/movement", "arduino/buttons"}
    assert store.status()["connected"] is True


def test_disconnect_then_reconnect_resubscribes(store):
    fake = FakeClient()
    worker = MqttWorker(store, client_factory=lambda: fake).start()
    worker.on_connect(fake, None, {}, FakeReason())
    worker.on_disconnect(fake, None, {}, "Unspecified error")
    assert store.status()["state"] == "reconnecting"
    worker.on_connect(fake, None, {}, FakeReason())
    assert len(fake.subscriptions) == 2
    assert store.status()["reconnects"] == 1


def test_refused_connection_sets_error(store):
    fake = FakeClient()
    worker = MqttWorker(store, client_factory=lambda: fake).start()
    worker.on_connect(fake, None, {}, FakeReason(failure=True))
    status = store.status()
    assert status["state"] == "error" and not status["connected"]
    assert fake.subscriptions == []
