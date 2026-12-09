# JSON data processing in Python

## json module
* `json.loads(text)` – str/bytes -> Python object. Raises `json.JSONDecodeError`
  (a subclass of `ValueError`) on invalid input.
* `json.dumps(obj)` – Python object -> str. `ensure_ascii=False` keeps "°C" readable,
  `indent=2` pretty-prints.
* Mapping: object -> dict, array -> list, string -> str, number -> int/float,
  true/false -> True/False, null -> None.
* Python's json accepts `NaN` and `Infinity` by default; reject them with
  `math.isfinite()` or `parse_constant`, because they are not valid JSON for browsers.

## Robust parsing of untrusted payloads (MQTT)
```python
import json, math

def parse(payload: bytes) -> dict:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("not UTF-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("invalid JSON")
    if not isinstance(data, dict) or not data:
        raise ValueError("expected a non-empty JSON object")
    for k, v in data.items():
        if isinstance(v, float) and not math.isfinite(v):
            raise ValueError(f"{k} is not finite")
    return data
```
Rules: always validate type (`isinstance`), check for required keys, limit payload size,
never `eval()` a payload, convert numeric strings with `float()` inside try/except.

## Flattening nested objects
`{"accel": {"x": 1, "y": 2}}` -> `{"accel.x": 1, "accel.y": 2}` with a recursive function;
this gives a uniform `{field: value}` structure for display.

## JSON in Flask
`jsonify(dict)` builds a response; `request.get_json()` reads a JSON request body;
the test client offers `response.get_json()` and `response.is_json`.

## JSON in JavaScript
`const data = await (await fetch("/api/sensors")).json();` and `JSON.stringify(obj)`.
