# Flask web application development

## Minimal application and the application factory
```python
from flask import Flask, jsonify, render_template

def create_app(config=None):
    app = Flask(__name__)          # templates/ and static/ are next to this module
    if config:
        app.config.update(config)

    @app.route("/")
    def index():
        return render_template("index.html", title="Dashboard")

    @app.route("/api/data")
    def data():
        return jsonify({"value": 42})   # Content-Type: application/json
    return app
```
The factory pattern (`create_app`) lets tests create an isolated app with different
configuration (for example without starting background threads).

## Routing
* `@app.route("/items/<name>")` – variable parts are passed as arguments.
* `@app.route("/x", methods=["GET", "POST"])`.
* `request.args.get("limit", default=10, type=int)` reads query parameters safely.
* Return a tuple to set the status code: `return jsonify(error="not found"), 404`.
* `@app.errorhandler(404)` customises error responses.

## Templates (Jinja2)
`render_template("index.html", sensors=sensors)`; in the template:
`{% for name, s in sensors.items() %} ... {{ s.title }} ... {% endfor %}`.
Values are HTML-escaped automatically. Static files: `{{ url_for('static', filename='app.js') }}`.

## Running
* Development: `app.run(host="0.0.0.0", port=5000, threaded=True)`. `threaded=True`
  (the default since Flask 1.0) serves each request in its own thread.
* Do not use the reloader (`debug=True`) together with background threads: the reloader
  starts the module twice, which would start two MQTT clients. Use `use_reloader=False`.
* Production: `gunicorn -w 1 --threads 8 -b 0.0.0.0:5000 app:app` (one worker process,
  because in-memory state is not shared between processes).

## Health endpoint
A `/health` route returning `{"status": "ok"}` is used by Docker HEALTHCHECK and by the
CI/CD pipeline to verify that the deployed application is available.

## Testing
`app.test_client()` sends requests without a real server:
```python
client = create_app().test_client()
r = client.get("/api/data")
assert r.status_code == 200 and r.get_json() == {"value": 42}
```
