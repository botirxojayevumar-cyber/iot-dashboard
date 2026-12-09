"""Flask availability and JSON API responses."""


def test_dashboard_page_available(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    for topic in ("arduino/thermo", "arduino/distance", "arduino/knob",
                  "arduino/movement", "arduino/buttons"):
        assert topic in html
    assert "dashboard.js" in html


def test_static_files_served(client):
    assert client.get("/static/dashboard.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_sensors_api_without_data(client):
    response = client.get("/api/sensors")
    assert response.status_code == 200
    assert response.is_json
    body = response.get_json()
    assert set(body["sensors"]) == {"thermo", "distance", "knob", "movement", "buttons"}
    assert all(s["values"] is None for s in body["sensors"].values())
    assert body["mqtt"]["connected"] is False


def test_sensors_api_with_data(client, store):
    store.update("thermo", {"temperature": 24.0, "humidity": 40})
    body = client.get("/api/sensors").get_json()
    thermo = body["sensors"]["thermo"]
    assert thermo["values"] == {"temperature": 24.0, "humidity": 40}
    assert thermo["units"] == {"temperature": "°C", "humidity": "%RH"}
    assert thermo["topic"] == "arduino/thermo"
    assert thermo["stale"] is False


def test_single_sensor_api(client, store):
    assert client.get("/api/sensors/knob").get_json()["values"] is None
    store.update("knob", {"position": 3})
    assert client.get("/api/sensors/knob").get_json()["values"] == {"position": 3}


def test_unknown_sensor_returns_404_json(client):
    response = client.get("/api/sensors/pressure")
    assert response.status_code == 404
    assert "error" in response.get_json()
    assert client.get("/api/history/pressure").status_code == 404
    assert client.get("/api/nothing").get_json() == {"error": "not found"}


def test_history_api(client, store, clock):
    for i in range(5):
        clock.now += 1
        store.update("distance", {"distance": i})
    body = client.get("/api/history/distance?limit=3").get_json()
    assert [p["values"]["distance"] for p in body["points"]] == [2, 3, 4]


def test_status_api(client, store, worker):
    worker.handle("arduino/thermo", b"garbage!")
    worker.handle("foo/bar", b"1")
    body = client.get("/api/status").get_json()
    assert body["messages"]["invalid"] == 1
    assert body["messages"]["unsupported"] == 1
    assert body["mqtt"]["state"] == "disabled"
