import pytest
from dashboard.web import create_app, config
from dashboard.store import SensorStore

@pytest.fixture
def client():
    app = create_app(store=SensorStore(), start_mqtt=False)
    app.config["TESTING"] = True
    return app.test_client()

def test_api_sensors_temperature_alert(client):
    client.set_sensor_data("thermo", {"temperature": 35})
    response = client.get("/api/sensors/thermo")
    data = response.get_json()
    assert data["sensors"]["thermo"]["alert"] is True

def test_api_sensors_temperature_no_alert(client):
    client.set_sensor_data("thermo", {"temperature": 20})
    response = client.get("/api/sensors/thermo")
    data = response.get_json()
    assert data["sensors"]["thermo"]["alert"] is False
