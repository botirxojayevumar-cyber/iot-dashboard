# Automated software testing with pytest

## Basics
* Test files `test_*.py`, test functions `test_*`, plain `assert` statements.
* Run: `python -m pytest -v`; JUnit report for Jenkins: `--junitxml=results.xml`.
* `pytest.ini` / `pyproject.toml` configure `testpaths`, options.

## Fixtures
```python
import pytest

@pytest.fixture
def store():
    return SensorStore()

@pytest.fixture
def client(store):
    app = create_app(store=store, start_mqtt=False)
    app.config["TESTING"] = True
    return app.test_client()
```
Shared fixtures go into `tests/conftest.py`.

## Parametrisation
```python
@pytest.mark.parametrize("payload", [b"", b"{bad", b"[]"])
def test_invalid(payload):
    with pytest.raises(MalformedPayloadError):
        parse_payload(payload)
```

## Testing without hardware or broker
* Do not connect to the real MQTT broker in unit tests: call the message-handling function
  directly (`worker.handle(topic, payload)`) or call callbacks with fake objects
  (`types.SimpleNamespace(topic=..., payload=...)`).
* Inject dependencies (a `client_factory`, a `clock` function) so tests can replace them
  with fakes. `unittest.mock.MagicMock` / `monkeypatch` are alternatives.
* Disable background services with an environment variable (`MQTT_ENABLED=0`).
* Use a fake clock to test time-dependent behaviour (stale data) deterministically.

## What to test in an IoT dashboard
payload parsing (valid/invalid), unsupported topics, storage and retrieval, history limits,
thread safety, connection-status changes, Flask routes (status codes, JSON content),
behaviour when no data is available.

## Syntax validation
`python -m py_compile file.py` or `python -m compileall -q .` fails on syntax errors —
a fast first stage in a CI pipeline.
