from flask import Flask, jsonify, render_template, request

from . import config
from .mqtt_client import MqttWorker
from .processing import unit_for
from .store import SensorStore

def create_app(store=None, start_mqtt=None):
    app = Flask(__name__)
    store = store or SensorStore()
    app.config["STORE"] = store
    started = time.time()

    if start_mqtt is None:
        start_mqtt = config.MQTT_ENABLED
    worker = MqttWorker(store).start() if start_mqtt else None
    if worker is None:
        store.set_status("disabled", False)
    app.config["MQTT_WORKER"] = worker

    def sensor_meta():
        return {
            name: {"title": config.SENSOR_TITLES.get(name, name), "topic": topic}
            for topic, name in config.TOPICS.items()
        }

    @app.route("/")
    def index():
        return render_template("index.html", sensors=sensor_meta(),
                               broker=f"{config.MQTT_HOST}:{config.MQTT_PORT}")

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "uptime": round(time.time() - started, 1)})

    @app.route("/api/status")
    def api_status():
        return jsonify({"mqtt": store.status(), "messages": store.stats(),
                        "server_time": time.time()})

    @app.route("/api/sensors")
    def api_sensors():
        data = store.get_all()
        meta = sensor_meta()
        for name, entry in data.items():
            entry.update(meta.get(name, {}))
            entry["units"] = {f: unit_for(f) for f in (entry["values"] or {})}
            if name in config.ALERT_THRESHOLDS:
                for field, threshold in config.ALERT_THRESHOLDS[name].items():
                    if field in entry["values"]:
                        if (field.endswith("_max") and entry["values"][field] > threshold["max"]) or \
                           (field.endswith("_min") and entry["values"][field] < threshold["min"]):
                            entry["alert"] = True
                            break
            else:
                entry["alert"] = False
        return jsonify({"sensors": data, "mqtt": store.status(), "server_time": time.time()})

    @app.route("/api/sensors/<name>")
    def api_sensor(name):
        if name not in store.sensors:
            return jsonify({"error": f"unknown sensor '{name}'"}), 404
        entry = store.get(name)
        if entry is None:
            return jsonify({"sensor": name, "values": None, "timestamp": None})
        units = {f: unit_for(f) for f in entry["values"]}
        return jsonify({"sensor": name, **entry, "units": units})

    @app.route("/api/history/<name>")
    def api_history(name):
        if name not in store.sensors:
            return jsonify({"error": f"unknown sensor '{name}'"}), 404
        limit = request.args.get("limit", default=config.HISTORY_SIZE, type=int)
        return jsonify({"sensor": name, "points": store.history(name, limit)})

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "not found"}), 404
        return "Not found", 404

    return app
