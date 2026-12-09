"""Sensor data storage and retrieval, including thread safety."""
import threading

import pytest


def test_empty_store_returns_no_data(store):
    data = store.get_all()
    assert set(data) == {"thermo", "distance", "knob", "movement", "buttons"}
    assert all(entry["values"] is None and entry["stale"] for entry in data.values())
    assert store.get("thermo") is None


def test_update_and_get(store, clock):
    store.update("thermo", {"temperature": 22.1})
    assert store.get("thermo") == {"values": {"temperature": 22.1}, "timestamp": clock.now}


def test_latest_value_wins_and_history_kept(store, clock):
    store.update("distance", {"distance": 100})
    clock.now += 1
    store.update("distance", {"distance": 120})
    assert store.get("distance")["values"] == {"distance": 120}
    assert [p["values"]["distance"] for p in store.history("distance")] == [100, 120]
    assert store.get_all()["distance"]["messages"] == 2


def test_history_is_bounded(clock):
    from dashboard.store import SensorStore
    small = SensorStore(history_size=3, clock=clock)
    for i in range(10):
        small.update("knob", {"position": i})
    assert [p["values"]["position"] for p in small.history("knob")] == [7, 8, 9]
    assert len(small.history("knob", limit=2)) == 2


def test_stale_detection(store, clock):
    store.update("thermo", {"temperature": 20})
    assert store.get_all()["thermo"]["stale"] is False
    clock.now += 100
    entry = store.get_all()["thermo"]
    assert entry["stale"] is True and entry["age"] == 100


def test_returned_data_is_a_copy(store):
    store.update("buttons", {"a": False})
    store.get("buttons")["values"]["a"] = True
    store.history("buttons")[0]["values"]["a"] = True
    assert store.get("buttons")["values"]["a"] is False
    assert store.history("buttons")[0]["values"]["a"] is False


def test_unknown_sensor_and_bad_values(store):
    with pytest.raises(KeyError):
        store.update("pressure", {"value": 1})
    with pytest.raises(ValueError):
        store.update("thermo", {})
    with pytest.raises(KeyError):
        store.history("pressure")


def test_status_and_reconnect_counter(store):
    assert store.status()["connected"] is False
    store.set_status("connected", True)
    store.set_status("reconnecting", False, error="lost")
    store.set_status("connected", True)
    status = store.status()
    assert status["connected"] is True and status["reconnects"] == 1
    assert status["last_error"] == "lost"


def test_concurrent_updates_are_not_lost(store):
    def writer(n):
        for i in range(500):
            store.update("movement", {"x": n, "i": i})

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert store.get_all()["movement"]["messages"] == 8 * 500
    assert store.stats()["received"] == 8 * 500
