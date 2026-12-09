# Real-time web-based data visualisation

## Updating a page without reload
1. **Polling** – JavaScript calls a JSON API every N ms with `fetch()` and updates the DOM.
   Simple, works with any WSGI server, robust against reconnects.
2. **Server-Sent Events (SSE)** – the server keeps an HTTP response open
   (`Content-Type: text/event-stream`) and pushes `data: {...}\n\n` lines; browser uses
   `new EventSource("/stream")`, which reconnects automatically. Each client occupies a
   server thread.
3. **WebSocket** (Flask-SocketIO) – bidirectional, needs extra libraries.
For one sensor update per second, polling every 1 s is sufficient.

## Polling pattern
```javascript
async function poll() {
  try {
    const r = await fetch("/api/sensors", {cache: "no-store"});
    if (!r.ok) throw new Error("HTTP " + r.status);
    const data = await r.json();
    document.getElementById("temp").textContent = data.sensors.thermo.values.temperature;
  } catch (e) {
    document.getElementById("status").textContent = "server unreachable";
  } finally {
    setTimeout(poll, 1000);   // schedule the next poll even after an error
  }
}
poll();
```
Use `textContent` (not `innerHTML`) for data coming from devices to avoid HTML injection.

## SSE in Flask
```python
from flask import Response
import json, time

@app.route("/stream")
def stream():
    def gen():
        while True:
            yield f"data: {json.dumps(store.get_all())}\n\n"
            time.sleep(1)
    return Response(gen(), mimetype="text/event-stream")
```

## Charts
* Canvas 2D API: `ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(x,y); ctx.stroke();` –
  no external library, works offline (important in a closed lab network).
* Chart.js: `new Chart(canvas, {type: "line", data: {labels, datasets}})`, then
  `chart.data.datasets[0].data.push(v); chart.update("none");`.
* Keep a bounded history (e.g. last 60–120 points) per sensor.

## UX for IoT dashboards
* Show connection status (connected / reconnecting / error) with colour.
* Show the age of each value and mark values as "stale" when no update arrived for a while.
* Show "waiting for data" instead of errors when no data is available yet.
* Display units next to values (°C, %RH, mm, g).
