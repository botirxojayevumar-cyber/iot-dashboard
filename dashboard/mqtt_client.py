"""MQTT subscriber running in a background thread.

paho-mqtt's ``loop_start()`` runs the network loop in its own thread and
reconnects automatically after a lost connection (back-off configured with
``reconnect_delay_set``). ``connect_async`` makes sure the web server starts
even if the broker is offline at start-up.
"""
import logging

import paho.mqtt.client as mqtt

from . import config
from .processing import MalformedPayloadError, UnsupportedTopicError, process_message

log = logging.getLogger(__name__)


class MqttWorker:
    def __init__(self, store, host=None, port=None, topics=None, client_factory=None):
        self.store = store
        self.host = host or config.MQTT_HOST
        self.port = port or config.MQTT_PORT
        self.topics = dict(topics or config.TOPICS)
        self._client_factory = client_factory or self._default_client
        self.client = None

    @staticmethod
    def _default_client():
        return mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=config.MQTT_CLIENT_ID,
            clean_session=True,
        )

    # ---- lifecycle -----------------------------------------------------
    def start(self):
        self.client = self._client_factory()
        if config.MQTT_USERNAME:
            self.client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        self.client.reconnect_delay_set(config.MQTT_RECONNECT_MIN, config.MQTT_RECONNECT_MAX)
        self.store.set_status("connecting", False, broker=f"{self.host}:{self.port}")
        log.info("Connecting to MQTT broker %s:%s", self.host, self.port)
        self.client.connect_async(self.host, self.port, keepalive=config.MQTT_KEEPALIVE)
        self.client.loop_start()
        return self

    def stop(self):
        if self.client is not None:
            self.client.disconnect()
            self.client.loop_stop()
            self.store.set_status("stopped", False)

    # ---- callbacks (run in the paho network thread) -------------------
    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        if getattr(reason_code, "is_failure", False):
            self.store.set_status("error", False, error=f"connect refused: {reason_code}")
            log.warning("MQTT connection refused: %s", reason_code)
            return
        # (Re)subscribe on every connect: after a reconnect with a clean
        # session the broker has forgotten our subscriptions.
        client.subscribe([(topic, 0) for topic in self.topics])
        self.store.set_status("connected", True)
        log.info("MQTT connected, subscribed to %d topics", len(self.topics))

    def on_disconnect(self, client, userdata, flags, reason_code, properties=None):
        self.store.set_status("reconnecting", False, error=f"disconnected: {reason_code}")
        log.warning("MQTT disconnected (%s); paho will reconnect", reason_code)

    def on_message(self, client, userdata, message):
        self.handle(message.topic, message.payload)

    def handle(self, topic, payload):
        """Process one message. Never raises: bad data must not kill the loop."""
        try:
            sensor, values = process_message(topic, payload, self.topics)
            self.store.update(sensor, values)
            return True
        except UnsupportedTopicError:
            self.store.record_unsupported(topic)
            log.debug("Ignored message on unsupported topic %s", topic)
        except MalformedPayloadError as exc:
            self.store.record_invalid(topic, exc)
            log.warning("Malformed payload on %s: %s", topic, exc)
        except Exception as exc:  # defensive: keep the network thread alive
            self.store.record_invalid(topic, exc)
            log.exception("Unexpected error while processing %s", topic)
        return False
